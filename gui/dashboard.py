import gradio as gr
import plotly.graph_objects as go

from database.connection import get_connection
from gui.login import require_user


def get_dashboard_data(request: gr.Request):
    user = require_user(request, ('dispatcher', 'courier'))
    query = '''SELECT COUNT(*),
        COUNT(*) FILTER (WHERE current_status = 'created'),
        COUNT(*) FILTER (WHERE current_status = 'picked'),
        COUNT(*) FILTER (WHERE current_status = 'in_transit'),
        COUNT(*) FILTER (WHERE current_status = 'delivered'),
        COUNT(*) FILTER (WHERE current_status = 'returned')
        FROM parcels'''
    params = ()
    if user['role'] == 'courier':
        query += ' WHERE courier_id = %s'
        params = (user['courier_id'],)
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(query, params)
            total, created, picked, transit, delivered, returned = cursor.fetchone()

    completed = delivered + returned
    success = f'{100 * delivered / completed:.1f}%' if completed else 'N/A'
    metrics = [
        ('Total parcels', total, 'All shipments', 'blue'),
        ('In progress', created + picked + transit, 'Created · picked · in transit', 'cyan'),
        ('Delivered', delivered, 'Completed deliveries', 'green'),
        ('Success rate', success, 'Of completed shipments', 'violet'),
    ]
    cards = '<div class="kpi-grid">' + ''.join(
        f'<article class="kpi-card {color}"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div><div class="kpi-note">{note}</div></article>'
        for label, value, note, color in metrics
    ) + '</div>'
    labels = ['Created', 'Picked', 'In transit', 'Delivered', 'Returned']
    values = [created, picked, transit, delivered, returned]
    colors = ['#60a5fa', '#0284c7', '#14b8a6', '#059669', '#94a3b8']
    center = [dict(text=f'<b>{total}</b><br><span style="font-size:11px">TOTAL SHIPMENTS</span>',
                   x=.5, y=.5, xref='paper', yref='paper', showarrow=False,
                   font=dict(size=22, color='#15344f'))]
    fig = go.Figure()
    fig.add_trace(go.Pie(labels=labels if total else ['No shipments'],
        values=values if total else [1], hole=.68, sort=False,
        marker=dict(colors=colors if total else ['#e2e8f0'], line=dict(color='white',width=3)),
        textinfo='percent' if total else 'none', textposition='inside',
        hovertemplate='%{label}<br>%{value} parcels · %{percent}<extra></extra>' if total else 'No shipments<extra></extra>',
        showlegend=bool(total), name='Distribution'))
    fig.add_trace(go.Bar(x=values,y=labels,orientation='h',visible=False,
        marker=dict(color=colors), text=values, textposition='outside',
        cliponaxis=False, hovertemplate='%{y}: %{x} parcels<extra></extra>', showlegend=False))
    fig.update_layout(template='plotly_white', height=390,
        margin=dict(l=20,r=25,t=62,b=75), paper_bgcolor='#ffffff', plot_bgcolor='#ffffff',
        font=dict(color='#15344f',family='Segoe UI, Arial, sans-serif'),
        legend=dict(orientation='h',x=.5,xanchor='center',y=-.12,yanchor='top',font=dict(size=11)),
        annotations=center, xaxis=dict(visible=False,rangemode='tozero',gridcolor='#e2e8f0'),
        yaxis=dict(visible=False,autorange='reversed'),
        updatemenus=[dict(type='buttons',direction='right',x=.5,xanchor='center',y=1.2,yanchor='top',
            bgcolor='#eaf5fd',bordercolor='#c7dff0',font=dict(color='#15344f',size=11),
            buttons=[dict(label='Distribution',method='update',args=[{'visible':[True,False]},
                       {'annotations':center,'xaxis.visible':False,'yaxis.visible':False}]),
                     dict(label='Volume',method='update',args=[{'visible':[False,True]},
                       {'annotations':[],'xaxis.visible':True,'yaxis.visible':True}])])])
    table = [['Total parcels', str(total)]] + [[k, str(v)] for k,v in zip(labels,values)]
    table += [['Delivery success rate', success]]
    return cards, fig, table


def build_dashboard():
    with gr.Row():
        gr.Markdown('## Operations overview\nLive shipment metrics from PostgreSQL.')
        refresh = gr.Button('↻ Refresh data', variant='primary', scale=0)
    cards = gr.HTML('<div class="kpi-note">Loading shipment metrics…</div>')
    with gr.Row():
        with gr.Column(scale=3, elem_classes=['portal-panel']):
            gr.Markdown('### Shipment distribution')
            chart = gr.Plot(show_label=False)
        with gr.Column(scale=2, elem_classes=['portal-panel']):
            gr.Markdown('### Performance summary')
            table = gr.Dataframe(headers=['Metric', 'Value'], datatype=['str','str'], interactive=False)
    refresh.click(get_dashboard_data, inputs=[], outputs=[cards, chart, table])
    return cards, chart, table
