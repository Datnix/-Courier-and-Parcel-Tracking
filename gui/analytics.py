"""Dispatcher-only analytics for the warehouse created in Phase 7."""
import csv
import subprocess
import sys
import tempfile
import threading
from datetime import date
from pathlib import Path

import gradio as gr
import plotly.graph_objects as go
from psycopg import Error as DatabaseError
from psycopg.rows import dict_row

from database.connection import get_connection
from gui.login import require_user

ROOT = Path(__file__).resolve().parents[1]
ETL_LOCK = threading.Lock()
NAVY = '#15344f'
BLUE = '#0284c7'
TEAL = '#0d9488'
PURPLE = '#6366f1'


def parse_filters(start, end, zone):
    try:
        start_date = date.fromisoformat(start.strip()) if start and start.strip() else None
        end_date = date.fromisoformat(end.strip()) if end and end.strip() else None
    except ValueError:
        raise gr.Error('Use YYYY-MM-DD for dates.') from None
    if start_date and end_date and start_date > end_date:
        raise gr.Error('Start date must be on or before end date.')
    try:
        zone_id = int(zone or 0)
    except (ValueError, TypeError):
        raise gr.Error('Invalid zone.') from None
    conditions, params = [], []
    if start_date:
        conditions.append('f.date_id >= %s')
        params.append(start_date)
    if end_date:
        conditions.append('f.date_id <= %s')
        params.append(end_date)
    if zone_id:
        conditions.append('f.zone_id = %s')
        params.append(zone_id)
    where = ' WHERE ' + ' AND '.join(conditions) if conditions else ''
    return where, params, zone_id


def read_analytics(start, end, zone):
    """All charts are calculated from the same read-only warehouse snapshot."""
    where, params, zone_id = parse_filters(start, end, zone)
    base = ' FROM warehouse.fact_parcels f '
    try:
        with get_connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                cur.execute('SELECT zone_id, zone_name FROM warehouse.dim_zone ORDER BY zone_name')
                choices = [('All zones', 0)] + [(r['zone_name'], r['zone_id']) for r in cur.fetchall()]
                if zone_id not in {v for _, v in choices}:
                    raise gr.Error('Zone no longer available. Select All zones and refresh.')
                cur.execute('SELECT MAX(finished_at) AS loaded_at FROM warehouse.etl_runs WHERE status=\'success\'')
                loaded_at = cur.fetchone()['loaded_at']
                cur.execute('''SELECT COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE f.status_name='delivered') AS delivered,
                    COUNT(*) FILTER (WHERE f.status_name='returned') AS returned,
                    COALESCE(SUM(f.shipping_price) FILTER (WHERE f.status_name='delivered'), 0) AS delivered_value,
                    AVG(EXTRACT(EPOCH FROM (f.delivered_at-f.created_at))/3600)
                      FILTER (WHERE f.status_name='delivered') AS avg_hours,
                    COALESCE(SUM(f.total_attempts), 0) AS attempts,
                    COALESCE(SUM(f.failed_attempts), 0) AS failed_attempts'''+base+where, params)
                metrics = cur.fetchone()
                cur.execute('''SELECT DATE_TRUNC('month', f.date_id::timestamp)::date AS month,
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE f.status_name='delivered') AS delivered'''+base+where+''' GROUP BY 1 ORDER BY 1''', params)
                months = cur.fetchall()
                cur.execute('''SELECT COALESCE(z.zone_name, 'Unknown') AS zone,
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE f.status_name='delivered') AS delivered,
                    COALESCE(SUM(f.shipping_price) FILTER (WHERE f.status_name='delivered'), 0) AS delivered_value'''+base+''' LEFT JOIN warehouse.dim_zone z ON f.zone_id=z.zone_id'''+where+''' GROUP BY 1 ORDER BY delivered_value DESC, zone''', params)
                zones = cur.fetchall()
                cur.execute('''SELECT c.courier_id, c.courier_name,
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE f.status_name='delivered') AS delivered,
                    COUNT(*) FILTER (WHERE f.status_name='returned') AS returned'''+base+''' JOIN warehouse.dim_courier c ON f.courier_id=c.courier_id'''+where+''' GROUP BY c.courier_id, c.courier_name ORDER BY delivered DESC, total DESC, c.courier_id LIMIT 10''', params)
                couriers = cur.fetchall()
                cur.execute('''SELECT COALESCE(f.service_type, 'unknown') AS service,
                    COUNT(*) AS total'''+base+where+''' GROUP BY 1 ORDER BY 1''', params)
                services = cur.fetchall()
    except DatabaseError:
        raise gr.Error('Warehouse query failed. Run warehouse/schema.sql and the ETL pipeline; check PostgreSQL if the error persists.') from None
    return metrics, months, zones, couriers, services, choices, zone_id, loaded_at


def chart_layout(fig, height=335):
    fig.update_layout(template='plotly_white', height=height,
        margin=dict(l=15, r=25, t=28, b=40),
        paper_bgcolor='#ffffff', plot_bgcolor='#ffffff',
        font=dict(color=NAVY, family='Segoe UI, Arial, sans-serif'),
        legend=dict(orientation='h', y=1.06, x=0), hoverlabel=dict(bgcolor=NAVY, font_color='white'))
    fig.update_xaxes(gridcolor='#e5eff8')
    fig.update_yaxes(gridcolor='#e5eff8')
    return fig


def empty_chart():
    fig = chart_layout(go.Figure())
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    fig.add_annotation(text='No shipments in this selection', x=.5, y=.5,
        xref='paper', yref='paper', showarrow=False, font=dict(color='#526a82', size=15))
    return fig


def render_analytics(data):
    m, months, zones, couriers, services, choices, zone_id, loaded_at = data
    completed = m['delivered'] + m['returned']
    success = f"{100*m['delivered']/completed:.1f}%" if completed else 'N/A'
    hours = f"{m['avg_hours']:.1f} h" if m['avg_hours'] is not None else 'N/A'
    failure = f"{100*m['failed_attempts']/m['attempts']:.1f}%" if m['attempts'] else 'N/A'
    cards_data = [
        ('Shipments', f"{m['total']:,}", 'Selected period', 'blue'),
        ('Success rate', success, 'Delivered / completed', 'cyan'),
        ('Average delivery', hours, 'Creation to delivery', 'green'),
        ('Delivered value', f"{m['delivered_value']:,.2f}", 'EGP · not collected revenue', 'violet')]
    cards = '<div class="kpi-grid">' + ''.join(
        f'<article class="kpi-card {color}"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value" style="overflow-wrap:anywhere">{value}</div><div class="kpi-note">{note}</div></article>'
        for label, value, note, color in cards_data) + '</div>'

    trend = empty_chart()
    if months:
        x = [r['month'].isoformat()[:7] for r in months]
        trend = go.Figure()
        trend.add_trace(go.Bar(x=x, y=[r['total'] for r in months], name='Created shipments', marker_color='#93c5fd', hovertemplate='%{x}: %{y} shipments<extra></extra>'))
        trend.add_trace(go.Scatter(x=x, y=[r['delivered'] for r in months], name='Now delivered', mode='lines+markers', line=dict(color=TEAL, width=3), marker=dict(size=9), hovertemplate='%{x}: %{y} delivered<extra></extra>'))
        chart_layout(trend)
        trend.update_xaxes(type='category')
        trend.update_yaxes(rangemode='tozero', title='Shipments')

    zone_chart = empty_chart()
    if zones:
        zone_chart = chart_layout(go.Figure(go.Bar(
            y=[r['zone'] for r in zones], x=[float(r['delivered_value']) for r in zones],
            orientation='h', marker=dict(color=BLUE, line=dict(width=0)),
            hovertemplate='%{y}<br>%{x:,.2f} EGP<extra></extra>')))
        zone_chart.update_yaxes(autorange='reversed', automargin=True)
        zone_chart.update_xaxes(title='Delivered shipment value (EGP)', rangemode='tozero')

    ranking = empty_chart()
    if couriers:
        labels = [f"{r['courier_name']} (#{r['courier_id']})" for r in couriers]
        ranking = chart_layout(go.Figure(go.Bar(y=labels, x=[r['delivered'] for r in couriers],
            orientation='h', marker_color=TEAL, customdata=[[r['total'],r['returned']] for r in couriers],
            hovertemplate='%{y}<br>Delivered: %{x}<br>Total: %{customdata[0]}<br>Returned: %{customdata[1]}<extra></extra>')),
            height=max(335, 110+32*len(couriers)))
        ranking.update_yaxes(autorange='reversed', automargin=True)
        ranking.update_xaxes(rangemode='tozero', title='Delivered shipments')

    service_chart = empty_chart()
    if services:
        service_chart = chart_layout(go.Figure(go.Pie(labels=[r['service'].title() for r in services],
            values=[r['total'] for r in services], hole=.65,
            marker=dict(colors=[BLUE if r['service']=='standard' else PURPLE for r in services], line=dict(color='white',width=3)),
            hovertemplate='%{label}: %{value} · %{percent}<extra></extra>', textinfo='percent')))
        service_chart.add_annotation(text=f"<b>{m['total']}</b><br>Shipments", x=.5,y=.5,showarrow=False,font=dict(size=18,color=NAVY))
        service_chart.update_layout(legend=dict(orientation='h', y=-.05, x=.5, xanchor='center'))
    table = [[r['zone'], str(r['total']), str(r['delivered']), f"{r['delivered_value']:.2f}"] for r in zones]
    freshness = f'Last successful ETL: {loaded_at.isoformat()}' if loaded_at else 'No successful ETL run recorded.'
    summary = f"Delivery attempts: {m['attempts']} | Failed attempts: {m['failed_attempts']} | Attempt failure rate: {failure}"
    return cards, trend, zone_chart, ranking, service_chart, table, freshness, summary, gr.update(choices=choices, value=zone_id), None


def refresh_analytics(start, end, zone, request: gr.Request):
    require_user(request, ('dispatcher',))
    return render_analytics(read_analytics(start, end, zone))


def export_csv(start, end, zone, request: gr.Request):
    require_user(request, ('dispatcher',))
    data = read_analytics(start, end, zone)
    zones = data[2]
    # Only aggregated zone data; no customer or shipment identifiers.
    path = Path(tempfile.mkdtemp(prefix='courier_report_')) / 'zone_summary.csv'
    with path.open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['zone', 'total_shipments', 'delivered_shipments', 'delivered_value_egp'])
        for row in zones:
            name = str(row['zone'])
            if name.lstrip().startswith(('=', '+', '-', '@')) or name.startswith(('\t','\r','\n')):
                name = "'" + name
            writer.writerow([name, row['total'], row['delivered'], row['delivered_value']])
    gr.Info('CSV report generated.')
    return str(path)


def run_etl(request: gr.Request):
    require_user(request, ('dispatcher',))
    if not ETL_LOCK.acquire(blocking=False):
        raise gr.Error('ETL is already running from this application.')
    try:
        proc = subprocess.run([sys.executable, '-m', 'etl.pipeline'], cwd=ROOT,
            capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=180)
        if proc.returncode != 0:
            gr.Warning('ETL failed. Check logs/etl.log in your project.')
            return 'ETL failed. Review logs/etl.log locally. Warehouse changes depend on whether the load committed.'
        output = (proc.stderr + '\n' + proc.stdout).splitlines()
        # Display stage summaries, not raw tracebacks or connection details.
        lines = [line for line in output if line.startswith(('[EXTRACT]', '[TRANSFORM]', '[VALIDATION]', '[LOAD]')) or
                 any(phrase in line for phrase in (' | INFO | ETL Pipeline', ' | INFO | Starting ', ' | INFO | Extraction Completed', ' | INFO | Transformation Completed', ' | INFO | Loading Completed', ' | INFO | Pipeline Duration'))]
        gr.Info('ETL completed. Refresh analytics to see the new snapshot.')
        return '\n'.join(lines[-80:]) or 'ETL completed successfully.'
    except subprocess.TimeoutExpired:
        gr.Warning('ETL exceeded the 180-second limit. Check the log and warehouse before retrying.')
        return 'ETL timed out. Check logs/etl.log and warehouse state.'
    finally:
        ETL_LOCK.release()


def build_analytics():
    gr.Markdown('## Logistics analytics')
    with gr.Row():
        start = gr.Textbox(label='Created from (UTC)', placeholder='YYYY-MM-DD', value='')
        end = gr.Textbox(label='Created through (UTC)', placeholder='YYYY-MM-DD', value='')
        zone = gr.Dropdown(label='Shipping zone', choices=[('All zones', 0)], value=0, interactive=True)
    with gr.Row():
        refresh = gr.Button('↻ Apply filters / refresh', variant='primary')
        export = gr.Button('Export zone CSV')
    freshness = gr.Textbox(label='Warehouse snapshot', interactive=False)
    cards = gr.HTML('<div class="kpi-note">Refresh to load warehouse analytics.</div>')
    with gr.Row():
        with gr.Column(elem_classes=['portal-panel']):
            gr.Markdown('### Monthly shipment cohorts')
            trend = gr.Plot(show_label=False)
        with gr.Column(elem_classes=['portal-panel']):
            gr.Markdown('### Delivered value by zone')
            zone_chart = gr.Plot(show_label=False)
    with gr.Row():
        with gr.Column(elem_classes=['portal-panel']):
            gr.Markdown('### Courier ranking · top 10')
            ranking = gr.Plot(show_label=False)
        with gr.Column(elem_classes=['portal-panel']):
            gr.Markdown('### Standard vs express')
            service_chart = gr.Plot(show_label=False)
    gr.Markdown('### Zone summary')
    table = gr.Dataframe(headers=['Zone','Shipments','Delivered','Delivered value (EGP)'], datatype=['str']*4, interactive=False)
    summary = gr.Textbox(label='Delivery attempts', interactive=False)
    report = gr.File(label='Download zone summary', interactive=False)
    with gr.Accordion('ETL operations', open=False):
        run = gr.Button('Run ETL pipeline', variant='primary')
        log = gr.Textbox(label='Latest run output', lines=10, interactive=False)
        run.click(run_etl, inputs=[], outputs=log)
    inputs = [start, end, zone]
    outputs = [cards, trend, zone_chart, ranking, service_chart, table, freshness, summary, zone, report]
    refresh.click(refresh_analytics, inputs=inputs, outputs=outputs)
    export.click(export_csv, inputs=inputs, outputs=report)
    return inputs, outputs
