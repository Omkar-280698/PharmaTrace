import sqlite3
from pathlib import Path
from datetime import date
import pandas as pd
import streamlit as st
import plotly.express as px

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "pharmatrace.db"

st.set_page_config(page_title="PharmaTrace | Distribution Control Tower", page_icon="💊", layout="wide")

@st.cache_resource
def get_connection():
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

conn = get_connection()

@st.cache_data(ttl=30)
def read_df(query, params=()):
    return pd.read_sql_query(query, conn, params=params)

def money(x):
    return f"₹{x:,.0f}"

def section_note(msg):
    st.caption(msg)

# Sidebar
st.sidebar.title("💊 PharmaTrace")
st.sidebar.caption("Pharmaceutical Distribution Management")
page = st.sidebar.radio("Navigation", [
    "Overview", "Inventory & FEFO", "Batch Traceability", "Orders & Dispatches",
    "Procurement", "Expiry & Recall", "Data Explorer"
])
st.sidebar.divider()
st.sidebar.caption("Prototype database: SQLite · Synthetic academic dataset")
st.sidebar.caption(f"Database: {DB_PATH.name}")

# Common query views
if page == "Overview":
    st.title("Distribution Control Tower")
    st.write("A consolidated view of procurement, inventory, customer demand and batch risk.")
    k = read_df("""
        SELECT
          (SELECT COUNT(*) FROM medicines) AS medicines,
          (SELECT COUNT(*) FROM suppliers WHERE active_flag=1) AS suppliers,
          (SELECT COUNT(*) FROM customers WHERE active_flag=1) AS customers,
          (SELECT COUNT(*) FROM batches) AS batches,
          (SELECT COUNT(*) FROM customer_orders) AS orders,
          (SELECT COUNT(*) FROM dispatches) AS dispatches
    """).iloc[0]
    cols = st.columns(6)
    for col, label, val in zip(cols, ["Medicines", "Active suppliers", "Active customers", "Batches", "Orders", "Dispatches"], k.tolist()):
        col.metric(label, f"{int(val):,}")

    inv = read_df("""
        SELECT SUM(on_hand_qty) AS on_hand, SUM(reserved_qty) AS reserved,
               SUM(on_hand_qty-reserved_qty) AS available FROM inventory
    """).iloc[0]
    a,b,c = st.columns(3)
    a.metric("Physical stock", f"{int(inv.on_hand or 0):,} units")
    b.metric("Reserved stock", f"{int(inv.reserved or 0):,} units")
    c.metric("Net available stock", f"{int(inv.available or 0):,} units")

    left, right = st.columns(2)
    with left:
        ch = read_df("SELECT customer_channel, COUNT(*) AS orders FROM customer_orders o JOIN customers c USING(customer_id) GROUP BY customer_channel ORDER BY orders DESC")
        st.subheader("Orders by customer channel")
        if not ch.empty:
            st.plotly_chart(px.bar(ch, x="customer_channel", y="orders", text_auto=True, title="Order count by channel"), use_container_width=True)
    with right:
        status = read_df("SELECT order_status, COUNT(*) AS total FROM customer_orders GROUP BY order_status")
        st.subheader("Order status mix")
        if not status.empty:
            st.plotly_chart(px.pie(status, names="order_status", values="total", hole=.48), use_container_width=True)

    st.subheader("Inventory by warehouse")
    wh = read_df("SELECT w.warehouse_name, SUM(i.on_hand_qty) AS on_hand, SUM(i.reserved_qty) AS reserved, SUM(i.on_hand_qty-i.reserved_qty) AS available FROM inventory i JOIN warehouses w USING(warehouse_id) GROUP BY w.warehouse_id, w.warehouse_name ORDER BY available DESC")
    st.dataframe(wh, use_container_width=True, hide_index=True)

elif page == "Inventory & FEFO":
    st.title("Inventory & FEFO Allocation")
    section_note("Eligible stock excludes expired, recalled and non-approved batches. FEFO sorts by earliest expiry date.")
    medicines = read_df("SELECT medicine_id, medicine_name, strength FROM medicines ORDER BY medicine_name")
    opts = {f"{r.medicine_name} · {r.strength}": int(r.medicine_id) for r in medicines.itertuples()}
    selected = st.selectbox("Filter medicine", ["All medicines"] + list(opts))
    q = """SELECT w.warehouse_name, m.medicine_name, m.strength, b.batch_number, b.expiry_date,
             i.on_hand_qty, i.reserved_qty, (i.on_hand_qty-i.reserved_qty) AS available_qty
             FROM inventory i JOIN batches b USING(batch_id)
             JOIN purchase_order_lines pol USING(po_line_id)
             JOIN medicines m USING(medicine_id) JOIN warehouses w USING(warehouse_id)
             WHERE b.quality_status='Approved' AND b.recall_status='Not Recalled' AND b.expiry_date>DATE('now')
               AND (i.on_hand_qty-i.reserved_qty)>0 """
    params=[]
    if selected != "All medicines":
        q += " AND m.medicine_id=?"
        params.append(opts[selected])
    q += " ORDER BY b.expiry_date ASC, w.warehouse_name"
    df=read_df(q, tuple(params))
    st.subheader("FEFO-prioritised eligible stock")
    st.dataframe(df, use_container_width=True, hide_index=True)
    if not df.empty:
        st.download_button("Download eligible inventory CSV", df.to_csv(index=False).encode("utf-8"), "eligible_inventory.csv", "text/csv")
        st.info("FEFO recommendation only: this screen does not reserve or deduct stock. Actual allocation needs a controlled transaction and stock update.")
    else:
        st.warning("No eligible available stock matches this filter.")

elif page == "Batch Traceability":
    st.title("Batch Traceability")
    section_note("Trace a batch from supplier and purchase order through warehouse inventory to customer dispatches.")
    batches=read_df("SELECT b.batch_id,b.batch_number,m.medicine_name,m.strength,s.supplier_name,w.warehouse_name,b.manufacture_date,b.expiry_date,b.quality_status,b.recall_status FROM batches b JOIN purchase_order_lines pol USING(po_line_id) JOIN medicines m USING(medicine_id) JOIN purchase_orders po USING(po_id) JOIN suppliers s USING(supplier_id) JOIN warehouses w USING(warehouse_id) ORDER BY b.batch_number")
    batch_labels={f"{r.batch_number} · {r.medicine_name} {r.strength}":int(r.batch_id) for r in batches.itertuples()}
    choice=st.selectbox("Select batch", list(batch_labels))
    bid=batch_labels[choice]
    detail=read_df("SELECT b.*,m.medicine_name,m.strength,s.supplier_name,po.po_id,w.warehouse_name FROM batches b JOIN purchase_order_lines pol USING(po_line_id) JOIN medicines m USING(medicine_id) JOIN purchase_orders po USING(po_id) JOIN suppliers s USING(supplier_id) JOIN warehouses w USING(warehouse_id) WHERE b.batch_id=?",(bid,))
    st.subheader("Batch profile")
    st.dataframe(detail, use_container_width=True, hide_index=True)
    stock=read_df("SELECT on_hand_qty,reserved_qty,on_hand_qty-reserved_qty AS available_qty,last_updated FROM inventory WHERE batch_id=?",(bid,))
    st.subheader("Current inventory")
    st.dataframe(stock, use_container_width=True, hide_index=True)
    trace=read_df("""SELECT d.dispatch_id,d.dispatch_date,d.delivery_status,c.customer_name,c.customer_channel,
                    dl.dispatched_qty,dl.returned_qty,dl.return_disposition
                    FROM dispatch_lines dl JOIN dispatches d USING(dispatch_id)
                    JOIN customer_orders o USING(order_id) JOIN customers c USING(customer_id)
                    WHERE dl.batch_id=? ORDER BY d.dispatch_date""",(bid,))
    st.subheader("Downstream customer trace")
    if trace.empty:
        st.info("No dispatch records found for this batch.")
    else:
        st.dataframe(trace, use_container_width=True, hide_index=True)
        st.metric("Customers reached", int(trace.customer_name.nunique()))
        st.metric("Units dispatched", int(trace.dispatched_qty.sum()))

elif page == "Orders & Dispatches":
    st.title("Customer Orders & Dispatches")
    orders=read_df("""SELECT o.order_id,o.order_date,o.requested_delivery_date,o.order_status,c.customer_name,c.customer_channel,
                     COALESCE(ol.lines,0) AS lines,COALESCE(ol.ordered_units,0) AS ordered_units,
                     COALESCE(dl.dispatched_units,0) AS dispatched_units
                     FROM customer_orders o JOIN customers c USING(customer_id)
                     LEFT JOIN (SELECT order_id,COUNT(*) AS lines,SUM(ordered_qty) AS ordered_units
                                FROM order_lines GROUP BY order_id) ol USING(order_id)
                     LEFT JOIN (SELECT d.order_id,SUM(x.dispatched_qty) AS dispatched_units
                                FROM dispatches d JOIN dispatch_lines x USING(dispatch_id)
                                GROUP BY d.order_id) dl USING(order_id)
                     ORDER BY o.order_date DESC""")
    status=st.multiselect("Order status", sorted(orders.order_status.unique()), default=sorted(orders.order_status.unique()))
    shown=orders[orders.order_status.isin(status)]
    st.dataframe(shown, use_container_width=True, hide_index=True)
    st.download_button("Download order report", shown.to_csv(index=False).encode("utf-8"), "order_dispatch_report.csv", "text/csv")
    st.subheader("Dispatch line details")
    dispatch=read_df("""SELECT d.dispatch_id,d.dispatch_date,d.delivery_status,o.order_id,c.customer_name,
                       b.batch_number,m.medicine_name,dl.dispatched_qty,dl.returned_qty,dl.return_disposition
                       FROM dispatches d JOIN customer_orders o USING(order_id) JOIN customers c USING(customer_id)
                       JOIN dispatch_lines dl USING(dispatch_id) JOIN batches b USING(batch_id)
                       JOIN order_lines ol USING(order_line_id) JOIN medicines m USING(medicine_id)
                       ORDER BY d.dispatch_date DESC""")
    st.dataframe(dispatch, use_container_width=True, hide_index=True)

elif page == "Procurement":
    st.title("Procurement & Supplier Performance")
    po=read_df("""SELECT po.po_id,po.order_date,po.expected_date,po.po_status,s.supplier_name,s.supplier_type,
                COALESCE(pol.line_count,0) AS line_count,COALESCE(pol.po_value,0) AS po_value,
                COALESCE(br.received_units,0) AS received_units
                FROM purchase_orders po JOIN suppliers s USING(supplier_id)
                LEFT JOIN (SELECT po_id,COUNT(*) AS line_count,SUM(ordered_qty*unit_cost) AS po_value
                           FROM purchase_order_lines GROUP BY po_id) pol USING(po_id)
                LEFT JOIN (SELECT po_id,SUM(received_qty) AS received_units
                           FROM purchase_order_lines JOIN batches USING(po_line_id) GROUP BY po_id) br USING(po_id)
                ORDER BY po.order_date DESC""")
    st.dataframe(po, use_container_width=True, hide_index=True)
    st.subheader("Purchase order value by supplier")
    supplier=read_df("""SELECT s.supplier_name,ROUND(SUM(pol.ordered_qty*pol.unit_cost),2) AS ordered_value
                       FROM suppliers s JOIN purchase_orders po USING(supplier_id)
                       JOIN purchase_order_lines pol USING(po_id)
                       GROUP BY s.supplier_id ORDER BY ordered_value DESC""")
    if not supplier.empty:
        st.plotly_chart(px.bar(supplier,x="supplier_name",y="ordered_value",text_auto=".2s"),use_container_width=True)
    st.caption("PO value represents ordered value, not necessarily paid or fully received value.")

elif page == "Expiry & Recall":
    st.title("Expiry & Recall Control")
    today=date.today().isoformat()
    days=st.slider("Expiry horizon (days)",30,365,180,15)
    expiry=read_df("""SELECT m.medicine_name,m.strength,b.batch_number,w.warehouse_name,b.expiry_date,
                    CAST(julianday(b.expiry_date)-julianday(?) AS INTEGER) AS days_to_expiry,
                    i.on_hand_qty,i.reserved_qty,(i.on_hand_qty-i.reserved_qty) AS available_qty
                    FROM batches b JOIN purchase_order_lines pol USING(po_line_id)
                    JOIN medicines m USING(medicine_id) JOIN warehouses w USING(warehouse_id)
                    LEFT JOIN inventory i USING(batch_id)
                    WHERE b.expiry_date>=? AND b.expiry_date<=DATE(?, '+' || ? || ' days')
                    ORDER BY b.expiry_date""",(today,today,today,days))
    st.subheader(f"Batches expiring within {days} days")
    st.dataframe(expiry,use_container_width=True,hide_index=True)
    recall=read_df("""SELECT b.batch_number,m.medicine_name,b.recall_status,b.recall_reason,b.recall_date,
                    c.customer_name,c.customer_channel,d.dispatch_date,dl.dispatched_qty,dl.returned_qty
                    FROM batches b JOIN purchase_order_lines pol USING(po_line_id)
                    JOIN medicines m USING(medicine_id)
                    LEFT JOIN dispatch_lines dl USING(batch_id)
                    LEFT JOIN dispatches d USING(dispatch_id)
                    LEFT JOIN customer_orders o USING(order_id)
                    LEFT JOIN customers c USING(customer_id)
                    WHERE b.recall_status<>'Not Recalled' ORDER BY b.batch_number,d.dispatch_date""")
    st.subheader("Recall register and customer trace")
    if recall.empty: st.success("No batches are currently marked under recall or recall closed in this dataset.")
    else: st.dataframe(recall,use_container_width=True,hide_index=True)
    st.warning("This module provides traceability visibility. It does not send customer notifications or execute a formal recall workflow.")

elif page == "Data Explorer":
    st.title("Database Explorer")
    tables=[r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    table=st.selectbox("Choose a table",tables)
    df=read_df(f'SELECT * FROM "{table}" LIMIT 1000')
    st.caption(f"Showing up to 1,000 records from {table}")
    st.dataframe(df,use_container_width=True,hide_index=True)
    st.download_button("Download table CSV",df.to_csv(index=False).encode("utf-8"),f"{table}.csv","text/csv")

st.divider()
st.caption("PharmaTrace academic prototype · Uses the submitted synthetic dataset · Read-only interface")
