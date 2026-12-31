import sqlite3
from pathlib import Path
from datetime import date

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "pharmatrace.db"

st.set_page_config(
    page_title="PharmaTrace | Distribution Control Tower",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -----------------------------------------------------------------------------
# Visual system
# -----------------------------------------------------------------------------
NAVY = "#10243A"
NAVY_2 = "#173650"
TEAL = "#16A6A1"
INK = "#172B3A"
MUTED = "#637789"
PALE = "#F3F7FA"
BORDER = "#E2EAF0"

st.markdown(
    f"""
    <style>
      @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
      html, body, [class*="css"] {{ font-family: 'DM Sans', sans-serif; }}
      .stApp {{ background: #F4F7FA; color: {INK}; }}
      [data-testid="stHeader"] {{ background: rgba(244,247,250,.92); }}
      .block-container {{ padding-top: 1.55rem; padding-bottom: 2.5rem; max-width: 1500px; }}
      [data-testid="stSidebar"] {{ background: linear-gradient(180deg, {NAVY} 0%, #0B1B2B 100%); }}
      [data-testid="stSidebar"] * {{ color: #EAF3F8 !important; }}
      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {{ color: #B8CAD7 !important; }}
      [data-testid="stSidebar"] [role="radiogroup"] label {{
        background: rgba(255,255,255,.045); border: 1px solid rgba(255,255,255,.07);
        padding: .62rem .75rem; border-radius: 10px; margin: .22rem 0;
      }}
      [data-testid="stSidebar"] [role="radiogroup"] label:hover {{ background: rgba(22,166,161,.20); }}
      [data-testid="stSidebar"] [role="radiogroup"] label p {{ font-weight: 600; }}
      .brand-mark {{ display:flex; align-items:center; gap:11px; padding: 8px 2px 18px; }}
      .brand-icon {{ width:42px; height:42px; display:grid; place-items:center; border-radius:13px;
        background: linear-gradient(135deg,#1BC2B8,#087C8B); color:white; font-size:22px; box-shadow:0 7px 18px #061522; }}
      .brand-name {{ font-size:22px; font-weight:800; letter-spacing:-.7px; color:#fff; }}
      .brand-sub {{ color:#AFC3D1; font-size:10px; letter-spacing:1.5px; text-transform:uppercase; }}
      .eyebrow {{ color:{TEAL}; font-size:11px; font-weight:800; letter-spacing:1.8px; text-transform:uppercase; margin-bottom:5px; }}
      .hero {{ background:linear-gradient(115deg,{NAVY} 0%,{NAVY_2} 70%,#14576A 130%);
        border-radius:18px; padding:25px 28px; color:white; margin:0 0 20px; position:relative; overflow:hidden;
        box-shadow:0 10px 28px rgba(16,36,58,.10); }}
      .hero:after {{ content:'✚'; position:absolute; right:35px; top:-30px; font-size:160px; color:rgba(255,255,255,.045); font-weight:800; }}
      .hero h1 {{ color:#fff; font-size:30px; line-height:1.15; margin:0 0 8px; letter-spacing:-1px; }}
      .hero p {{ color:#D0E0E9; font-size:14px; margin:0; max-width:760px; }}
      .hero-tag {{ display:inline-block; margin-top:16px; padding:5px 10px; border:1px solid rgba(255,255,255,.2);
        border-radius:30px; color:#D9F7F4; font-size:11px; letter-spacing:.4px; }}
      .section-head {{ margin:22px 0 10px; }}
      .section-head h2 {{ font-size:19px; font-weight:800; color:{NAVY}; margin:0; letter-spacing:-.35px; }}
      .section-head p {{ color:{MUTED}; font-size:12px; margin:3px 0 0; }}
      .metric-card {{ background:#fff; border:1px solid {BORDER}; border-radius:14px; padding:15px 16px 13px;
        min-height:108px; box-shadow:0 3px 12px rgba(25,52,75,.035); }}
      .metric-label {{ color:{MUTED}; font-size:11px; font-weight:700; letter-spacing:.55px; text-transform:uppercase; }}
      .metric-value {{ color:{NAVY}; font-size:27px; font-weight:800; line-height:1.25; margin-top:7px; letter-spacing:-.7px; }}
      .metric-foot {{ color:#8A9BA8; font-size:10px; margin-top:2px; }}
      .panel {{ background:#fff; border:1px solid {BORDER}; border-radius:15px; padding:16px 18px; box-shadow:0 3px 12px rgba(25,52,75,.035); }}
      .panel-title {{ color:{NAVY}; font-weight:800; font-size:15px; margin-bottom:2px; }}
      .panel-sub {{ color:{MUTED}; font-size:11px; margin-bottom:8px; }}
      .status-pill {{ display:inline-block; padding:4px 9px; border-radius:20px; background:#E6F7F5; color:#087D79; font-size:10px; font-weight:800; }}
      .footer {{ color:#8293A0; font-size:11px; border-top:1px solid {BORDER}; padding-top:13px; margin-top:28px; }}
      div[data-testid="stDataFrame"] {{ border:1px solid {BORDER}; border-radius:12px; overflow:hidden; }}
      .stButton button, .stDownloadButton button {{ border-radius:9px; font-weight:700; }}
      .stButton button[kind="primary"] {{ background:{TEAL}; border-color:{TEAL}; }}
      div[data-baseweb="select"] > div, div[data-baseweb="input"] > div {{ border-radius:9px; }}
      h1,h2,h3 {{ color:{NAVY}; }}
      @media (max-width: 700px) {{ .hero {{ padding:20px; }} .hero h1 {{font-size:25px;}} .metric-value {{font-size:23px;}} }}
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# Database access
# -----------------------------------------------------------------------------
@st.cache_resource
def get_connection():
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}. Keep pharmatrace.db beside app.py.")
    connection = sqlite3.connect(DB_PATH, check_same_thread=False)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


conn = get_connection()


@st.cache_data(ttl=30)
def read_df(query, params=()):
    return pd.read_sql_query(query, conn, params=params)


def section_header(title, subtitle=""):
    st.markdown(
        f'<div class="section-head"><h2>{title}</h2><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def metric_card(label, value, foot=""):
    st.markdown(
        f'<div class="metric-card"><div class="metric-label">{label}</div>'
        f'<div class="metric-value">{value}</div><div class="metric-foot">{foot}</div></div>',
        unsafe_allow_html=True,
    )


def hero(title, subtitle, tag="PHARMACEUTICAL DISTRIBUTION MANAGEMENT"):
    st.markdown(
        f'<div class="hero"><div class="eyebrow">PharmaTrace / Control tower</div>'
        f'<h1>{title}</h1><p>{subtitle}</p><span class="hero-tag">{tag}</span></div>',
        unsafe_allow_html=True,
    )


def style_fig(fig, height=330):
    fig.update_layout(
        height=height,
        margin=dict(l=12, r=12, t=28, b=12),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans, sans-serif", color=INK, size=11),
        title=dict(font=dict(size=14, color=NAVY), x=0.02, xanchor="left"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        xaxis=dict(showgrid=False, zeroline=False, linecolor=BORDER),
        yaxis=dict(gridcolor="#EDF1F4", zeroline=False),
    )
    return fig


def show_table(df, key=None):
    st.dataframe(df, use_container_width=True, hide_index=True, height=min(440, 90 + 36 * max(len(df), 1)))


# -----------------------------------------------------------------------------
# Sidebar navigation
# -----------------------------------------------------------------------------
st.sidebar.markdown(
    '<div class="brand-mark"><div class="brand-icon">✚</div><div>'
    '<div class="brand-name">PharmaTrace</div><div class="brand-sub">Distribution intelligence</div>'
    '</div></div>',
    unsafe_allow_html=True,
)
st.sidebar.markdown("<div style='color:#AFC3D1;font-size:11px;font-weight:700;letter-spacing:1.4px;margin:8px 0;'>WORKSPACE</div>", unsafe_allow_html=True)
page = st.sidebar.radio(
    "Navigation",
    [
        "◈  Overview",
        "▦  Inventory & FEFO",
        "⌁  Batch Traceability",
        "▤  Orders & Dispatches",
        "⇄  Procurement",
        "⚑  Expiry & Recall",
        "▧  Data Explorer",
    ],
    label_visibility="collapsed",
)
page = page.split("  ", 1)[1]
st.sidebar.markdown("<div style='height:18px'></div><hr style='border-color:#294156'>", unsafe_allow_html=True)
st.sidebar.markdown("<div class='status-pill'>● DATABASE CONNECTED</div>", unsafe_allow_html=True)
st.sidebar.caption("SQLite · Synthetic academic dataset")
st.sidebar.caption("Read-only prototype")
st.sidebar.caption("All figures are based on the bundled demonstration database.")

# -----------------------------------------------------------------------------
# Overview
# -----------------------------------------------------------------------------
if page == "Overview":
    hero("Distribution Control Tower", "One connected view of medicines, suppliers, inventory, customer demand and batch risk.")
    k = read_df("""
        SELECT
          (SELECT COUNT(*) FROM medicines) AS medicines,
          (SELECT COUNT(*) FROM suppliers WHERE active_flag=1) AS suppliers,
          (SELECT COUNT(*) FROM customers WHERE active_flag=1) AS customers,
          (SELECT COUNT(*) FROM batches) AS batches,
          (SELECT COUNT(*) FROM customer_orders) AS orders,
          (SELECT COUNT(*) FROM dispatches) AS dispatches
    """).iloc[0]
    labels = [("MEDICINES", k.medicines), ("ACTIVE SUPPLIERS", k.suppliers), ("ACTIVE CUSTOMERS", k.customers),
              ("BATCHES", k.batches), ("CUSTOMER ORDERS", k.orders), ("DISPATCHES", k.dispatches)]
    metric_cols = st.columns(6)
    for col, (label, value) in zip(metric_cols, labels):
        with col:
            metric_card(label, f"{int(value):,}", "Live database count")

    inv = read_df("""
        SELECT SUM(on_hand_qty) AS on_hand, SUM(reserved_qty) AS reserved,
               SUM(on_hand_qty-reserved_qty) AS available FROM inventory
    """).iloc[0]
    section_header("Inventory position", "A snapshot of physical, reserved and available stock across the network.")
    stock_cols = st.columns(3)
    for col, label, value, foot in [
        (stock_cols[0], "PHYSICAL STOCK", inv.on_hand, "Units recorded in inventory"),
        (stock_cols[1], "RESERVED STOCK", inv.reserved, "Units committed to orders"),
        (stock_cols[2], "NET AVAILABLE", inv.available, "Physical stock less reservations"),
    ]:
        with col:
            metric_card(label, f"{int(value or 0):,}", foot)

    left, right = st.columns([1.05, .95], gap="large")
    with left:
        section_header("Customer demand mix", "Order volume grouped by customer channel.")
        ch = read_df("SELECT customer_channel, COUNT(*) AS orders FROM customer_orders o JOIN customers c USING(customer_id) GROUP BY customer_channel ORDER BY orders DESC")
        if not ch.empty:
            fig = px.bar(ch, x="customer_channel", y="orders", text_auto=True, color_discrete_sequence=[TEAL])
            fig.update_traces(marker_line_width=0, textposition="outside")
            st.plotly_chart(style_fig(fig, 315), use_container_width=True, config={"displayModeBar": False})
    with right:
        section_header("Order status overview", "Current mix of customer order statuses.")
        status = read_df("SELECT order_status, COUNT(*) AS total FROM customer_orders GROUP BY order_status")
        if not status.empty:
            fig = px.pie(status, names="order_status", values="total", hole=.62,
                         color_discrete_sequence=[TEAL, "#426A86", "#9BB9C8", "#E8B45B", "#D77C78"])
            fig.update_traces(textposition="outside", textinfo="percent+label")
            st.plotly_chart(style_fig(fig, 315), use_container_width=True, config={"displayModeBar": False})

    section_header("Warehouse stock position", "Available units by warehouse, with reserved and physical stock for context.")
    wh = read_df("SELECT w.warehouse_name, SUM(i.on_hand_qty) AS on_hand, SUM(i.reserved_qty) AS reserved, SUM(i.on_hand_qty-i.reserved_qty) AS available FROM inventory i JOIN warehouses w USING(warehouse_id) GROUP BY w.warehouse_id, w.warehouse_name ORDER BY available DESC")
    if not wh.empty:
        fig = px.bar(wh, x="warehouse_name", y=["available", "reserved"], barmode="group",
                     color_discrete_sequence=[TEAL, "#B9C9D4"], labels={"value": "Units", "variable": "Stock type", "warehouse_name": "Warehouse"})
        st.plotly_chart(style_fig(fig, 300), use_container_width=True, config={"displayModeBar": False})
        show_table(wh)

# -----------------------------------------------------------------------------
# Inventory & FEFO
# -----------------------------------------------------------------------------
elif page == "Inventory & FEFO":
    hero("Inventory & FEFO", "Prioritise eligible inventory by earliest expiry date and review stock availability.", "INVENTORY VISIBILITY · FEFO PRIORITISATION")
    medicines = read_df("SELECT medicine_id, medicine_name, strength FROM medicines ORDER BY medicine_name")
    opts = {f"{r.medicine_name} · {r.strength}": int(r.medicine_id) for r in medicines.itertuples()}
    selected = st.selectbox("Filter by medicine", ["All medicines"] + list(opts), label_visibility="visible")
    q = """SELECT w.warehouse_name, m.medicine_name, m.strength, b.batch_number, b.expiry_date,
             i.on_hand_qty, i.reserved_qty, (i.on_hand_qty-i.reserved_qty) AS available_qty
             FROM inventory i JOIN batches b USING(batch_id)
             JOIN purchase_order_lines pol USING(po_line_id)
             JOIN medicines m USING(medicine_id) JOIN warehouses w USING(warehouse_id)
             WHERE b.quality_status='Approved' AND b.recall_status='Not Recalled' AND b.expiry_date>DATE('now')
               AND (i.on_hand_qty-i.reserved_qty)>0 """
    params = []
    if selected != "All medicines":
        q += " AND m.medicine_id=?"
        params.append(opts[selected])
    q += " ORDER BY b.expiry_date ASC, w.warehouse_name"
    df = read_df(q, tuple(params))
    if not df.empty:
        c1, c2, c3 = st.columns(3)
        with c1: metric_card("ELIGIBLE BATCHES", f"{len(df):,}", "Rows matching the current filter")
        with c2: metric_card("AVAILABLE UNITS", f"{int(df.available_qty.sum()):,}", "After reserved quantities")
        with c3: metric_card("WAREHOUSES", f"{df.warehouse_name.nunique():,}", "With eligible stock")
        section_header("FEFO-prioritised stock", "Sorted by earliest expiry date. This is a recommendation view, not an automatic allocation.")
        show_table(df)
        st.download_button("Download eligible inventory CSV", df.to_csv(index=False).encode("utf-8"), "eligible_inventory.csv", "text/csv")
    else:
        st.warning("No eligible available stock matches this filter.")
    st.info("FEFO recommendation only: this screen does not reserve or deduct stock. Actual allocation needs a controlled transaction and stock update.")

# -----------------------------------------------------------------------------
# Batch traceability
# -----------------------------------------------------------------------------
elif page == "Batch Traceability":
    hero("Batch Traceability", "Follow a medicine batch from supplier and purchase order through warehouse inventory to customer dispatches.", "END-TO-END BATCH VISIBILITY")
    batches = read_df("SELECT b.batch_id,b.batch_number,m.medicine_name,m.strength,s.supplier_name,w.warehouse_name,b.manufacture_date,b.expiry_date,b.quality_status,b.recall_status FROM batches b JOIN purchase_order_lines pol USING(po_line_id) JOIN medicines m USING(medicine_id) JOIN purchase_orders po USING(po_id) JOIN suppliers s USING(supplier_id) JOIN warehouses w USING(warehouse_id) ORDER BY b.batch_number")
    batch_labels = {f"{r.batch_number} · {r.medicine_name} {r.strength}": int(r.batch_id) for r in batches.itertuples()}
    if batch_labels:
        choice = st.selectbox("Select a batch to trace", list(batch_labels))
        bid = batch_labels[choice]
        detail = read_df("SELECT b.*,m.medicine_name,m.strength,s.supplier_name,po.po_id,w.warehouse_name FROM batches b JOIN purchase_order_lines pol USING(po_line_id) JOIN medicines m USING(medicine_id) JOIN purchase_orders po USING(po_id) JOIN suppliers s USING(supplier_id) JOIN warehouses w USING(warehouse_id) WHERE b.batch_id=?", (bid,))
        stock = read_df("SELECT on_hand_qty,reserved_qty,on_hand_qty-reserved_qty AS available_qty,last_updated FROM inventory WHERE batch_id=?", (bid,))
        trace = read_df("""SELECT d.dispatch_id,d.dispatch_date,d.delivery_status,c.customer_name,c.customer_channel,
                        dl.dispatched_qty,dl.returned_qty,dl.return_disposition
                        FROM dispatch_lines dl JOIN dispatches d USING(dispatch_id)
                        JOIN customer_orders o USING(order_id) JOIN customers c USING(customer_id)
                        WHERE dl.batch_id=? ORDER BY d.dispatch_date""", (bid,))
        d = detail.iloc[0]
        a, b, c = st.columns(3)
        with a: metric_card("BATCH NUMBER", str(d.batch_number), "Selected batch")
        with b: metric_card("QUALITY STATUS", str(d.quality_status), "Recorded batch status")
        with c: metric_card("RECALL STATUS", str(d.recall_status), "Recorded recall status")
        section_header("Batch origin and profile", "Supplier, purchase order, medicine and warehouse information.")
        show_table(detail)
        section_header("Current inventory", "Stock quantities currently associated with this batch.")
        show_table(stock)
        section_header("Downstream customer trace", "Dispatch records associated with the selected batch.")
        if trace.empty:
            st.info("No dispatch records found for this batch.")
        else:
            m1, m2 = st.columns(2)
            with m1: metric_card("CUSTOMERS REACHED", f"{trace.customer_name.nunique():,}", "Distinct customers in dispatch records")
            with m2: metric_card("UNITS DISPATCHED", f"{int(trace.dispatched_qty.sum()):,}", "Total dispatched quantity")
            show_table(trace)
    else:
        st.info("No batch records are available in the database.")

# -----------------------------------------------------------------------------
# Orders & dispatches
# -----------------------------------------------------------------------------
elif page == "Orders & Dispatches":
    hero("Orders & Dispatches", "Review customer orders, fulfilment progress and batch-level dispatch records.", "CUSTOMER FULFILMENT")
    orders = read_df("""SELECT o.order_id,o.order_date,o.requested_delivery_date,o.order_status,c.customer_name,c.customer_channel,
                     COALESCE(ol.lines,0) AS lines,COALESCE(ol.ordered_units,0) AS ordered_units,
                     COALESCE(dl.dispatched_units,0) AS dispatched_units
                     FROM customer_orders o JOIN customers c USING(customer_id)
                     LEFT JOIN (SELECT order_id,COUNT(*) AS lines,SUM(ordered_qty) AS ordered_units
                                FROM order_lines GROUP BY order_id) ol USING(order_id)
                     LEFT JOIN (SELECT d.order_id,SUM(x.dispatched_qty) AS dispatched_units
                                FROM dispatches d JOIN dispatch_lines x USING(dispatch_id)
                                GROUP BY d.order_id) dl USING(order_id)
                     ORDER BY o.order_date DESC""")
    if not orders.empty:
        f1, f2 = st.columns([1, 2])
        with f1:
            status_options = sorted(orders.order_status.dropna().unique())
            status = st.multiselect("Filter order status", status_options, default=status_options)
        shown = orders[orders.order_status.isin(status)]
        a, b, c = st.columns(3)
        with a: metric_card("ORDERS SHOWN", f"{len(shown):,}", "After status filter")
        with b: metric_card("ORDERED UNITS", f"{int(shown.ordered_units.sum()):,}", "Across selected orders")
        with c: metric_card("DISPATCHED UNITS", f"{int(shown.dispatched_units.sum()):,}", "Across selected orders")
        section_header("Customer order register", "Order dates, status, channel and fulfilment quantities.")
        show_table(shown)
        st.download_button("Download order report", shown.to_csv(index=False).encode("utf-8"), "order_dispatch_report.csv", "text/csv")
    section_header("Dispatch line details", "Shipment-level details with customer and batch references.")
    dispatch = read_df("""SELECT d.dispatch_id,d.dispatch_date,d.delivery_status,o.order_id,c.customer_name,
                       b.batch_number,m.medicine_name,dl.dispatched_qty,dl.returned_qty,dl.return_disposition
                       FROM dispatches d JOIN customer_orders o USING(order_id) JOIN customers c USING(customer_id)
                       JOIN dispatch_lines dl USING(dispatch_id) JOIN batches b USING(batch_id)
                       JOIN order_lines ol USING(order_line_id) JOIN medicines m USING(medicine_id)
                       ORDER BY d.dispatch_date DESC""")
    show_table(dispatch)

# -----------------------------------------------------------------------------
# Procurement
# -----------------------------------------------------------------------------
elif page == "Procurement":
    hero("Procurement & Supplier Performance", "Connect purchase orders with supplier activity, ordered value and received quantities.", "SUPPLIER & PROCUREMENT VISIBILITY")
    po = read_df("""SELECT po.po_id,po.order_date,po.expected_date,po.po_status,s.supplier_name,s.supplier_type,
                COALESCE(pol.line_count,0) AS line_count,COALESCE(pol.po_value,0) AS po_value,
                COALESCE(br.received_units,0) AS received_units
                FROM purchase_orders po JOIN suppliers s USING(supplier_id)
                LEFT JOIN (SELECT po_id,COUNT(*) AS line_count,SUM(ordered_qty*unit_cost) AS po_value
                           FROM purchase_order_lines GROUP BY po_id) pol USING(po_id)
                LEFT JOIN (SELECT po_id,SUM(received_qty) AS received_units
                           FROM purchase_order_lines JOIN batches USING(po_line_id) GROUP BY po_id) br USING(po_id)
                ORDER BY po.order_date DESC""")
    if not po.empty:
        a, b, c = st.columns(3)
        with a: metric_card("PURCHASE ORDERS", f"{len(po):,}", "Recorded purchase orders")
        with b: metric_card("ORDERED VALUE", f"₹{po.po_value.sum():,.0f}", "Total value of orders")
        with c: metric_card("RECEIVED UNITS", f"{int(po.received_units.sum()):,}", "Recorded received quantities")
    section_header("Purchase order register", "Supplier, status, order value and received units.")
    show_table(po)
    section_header("Purchase order value by supplier", "Ordered value aggregated across purchase-order lines.")
    supplier = read_df("""SELECT s.supplier_name,ROUND(SUM(pol.ordered_qty*pol.unit_cost),2) AS ordered_value
                       FROM suppliers s JOIN purchase_orders po USING(supplier_id)
                       JOIN purchase_order_lines pol USING(po_id)
                       GROUP BY s.supplier_id ORDER BY ordered_value DESC""")
    if not supplier.empty:
        fig = px.bar(supplier, x="ordered_value", y="supplier_name", orientation="h", text_auto=".2s",
                     color_discrete_sequence=[TEAL], labels={"ordered_value": "Ordered value (₹)", "supplier_name": "Supplier"})
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(style_fig(fig, max(300, 42 * len(supplier) + 80)), use_container_width=True, config={"displayModeBar": False})
    st.caption("PO value represents ordered value, not necessarily paid or fully received value.")

# -----------------------------------------------------------------------------
# Expiry & recall
# -----------------------------------------------------------------------------
elif page == "Expiry & Recall":
    hero("Expiry & Recall Control", "Identify batches approaching expiry and inspect the customer trace for recalled batches.", "BATCH RISK MONITORING")
    today = date.today().isoformat()
    days = st.slider("Expiry horizon (days)", 30, 365, 180, 15)
    expiry = read_df("""SELECT m.medicine_name,m.strength,b.batch_number,w.warehouse_name,b.expiry_date,
                    CAST(julianday(b.expiry_date)-julianday(?) AS INTEGER) AS days_to_expiry,
                    i.on_hand_qty,i.reserved_qty,(i.on_hand_qty-i.reserved_qty) AS available_qty
                    FROM batches b JOIN purchase_order_lines pol USING(po_line_id)
                    JOIN medicines m USING(medicine_id) JOIN warehouses w USING(warehouse_id)
                    LEFT JOIN inventory i USING(batch_id)
                    WHERE b.expiry_date>=? AND b.expiry_date<=DATE(?, '+' || ? || ' days')
                    ORDER BY b.expiry_date""", (today, today, today, days))
    if not expiry.empty:
        a, b = st.columns(2)
        with a: metric_card("BATCHES IN HORIZON", f"{len(expiry):,}", f"Next {days} days")
        with b: metric_card("AVAILABLE UNITS", f"{int(expiry.available_qty.fillna(0).sum()):,}", "Across listed batches")
    section_header(f"Batches expiring within {days} days", "Expiry horizon is calculated from the current date.")
    show_table(expiry)
    st.download_button("Download expiry report", expiry.to_csv(index=False).encode("utf-8"), "expiry_report.csv", "text/csv")
    recall = read_df("""SELECT b.batch_number,m.medicine_name,b.recall_status,b.recall_reason,b.recall_date,
                    c.customer_name,c.customer_channel,d.dispatch_date,dl.dispatched_qty,dl.returned_qty
                    FROM batches b JOIN purchase_order_lines pol USING(po_line_id)
                    JOIN medicines m USING(medicine_id)
                    LEFT JOIN dispatch_lines dl USING(batch_id)
                    LEFT JOIN dispatches d USING(dispatch_id)
                    LEFT JOIN customer_orders o USING(order_id)
                    LEFT JOIN customers c USING(customer_id)
                    WHERE b.recall_status<>'Not Recalled' ORDER BY b.batch_number,d.dispatch_date""")
    section_header("Recall register and customer trace", "Downstream dispatch visibility for batches marked with a recall status.")
    if recall.empty:
        st.success("No batches are currently marked under recall or recall closed in this dataset.")
    else:
        show_table(recall)
    st.warning("This module provides traceability visibility. It does not send customer notifications or execute a formal recall workflow.")

# -----------------------------------------------------------------------------
# Data explorer
# -----------------------------------------------------------------------------
elif page == "Data Explorer":
    hero("Database Explorer", "Inspect the relational tables behind PharmaTrace and export selected records for analysis.", "SQLITE DATA TRANSPARENCY")
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    table = st.selectbox("Choose a database table", tables)
    df = read_df(f'SELECT * FROM "{table}" LIMIT 1000')
    a, b = st.columns(2)
    with a: metric_card("SELECTED TABLE", table, "SQLite table")
    with b: metric_card("ROWS DISPLAYED", f"{len(df):,}", "Maximum 1,000 records")
    section_header("Table records", f"Showing up to 1,000 records from {table}.")
    show_table(df)
    st.download_button("Download table as CSV", df.to_csv(index=False).encode("utf-8"), f"{table}.csv", "text/csv")

st.markdown(
    '<div class="footer">PHARMATRACE · Academic database prototype · Synthetic dataset · Read-only interface<br>'
    'FEFO is displayed as an eligibility and prioritisation view; stock is not automatically allocated or deducted.</div>',
    unsafe_allow_html=True,
)
