import gradio as gr

from database.connection import get_connection
from models.customer import Customer
from repositories.customer_repository import CustomerRepository
from services.pricing_service import PricingService
from services.dispatch_service import DispatchService
from gui.login import require_user, positive_id


def load_reference_data(request: gr.Request):
    require_user(request, ('dispatcher',))
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute('SELECT customer_id, full_name FROM customers ORDER BY full_name, customer_id')
            customers = [(f'{name} · #{cid}', cid) for cid, name in cursor.fetchall()]
            cursor.execute('SELECT zone_id, zone_name FROM zones ORDER BY zone_name')
            zones = [(name, zid) for zid, name in cursor.fetchall()]
    return gr.update(choices=customers, value=None), gr.update(choices=zones, value=None)


def create_customer(full_name, phone, email, address, request: gr.Request):
    require_user(request, ('dispatcher',))
    if not all((full_name.strip(), phone.strip(), address.strip())):
        raise gr.Error('Name, phone and address are required.')
    customer = Customer(full_name=full_name.strip(), phone=phone.strip(),
                        email=email.strip() or None, address=address.strip())
    with get_connection() as conn:
        result = CustomerRepository(conn).create(customer)
    gr.Info('Customer registered. Refresh the customer and zone lists.')
    return f'Customer created! ID: {result.customer_id}'


def calculate_shipping(zone_id, weight, service_type, request: gr.Request):
    require_user(request, ('dispatcher',))
    if zone_id is None or weight is None:
        return 'Select a zone and enter the weight'
    try:
        amount = PricingService.get_shipping_price(positive_id(zone_id), weight, service_type)
        return f'{amount:,.2f} EGP'
    except ValueError as error:
        return str(error)


def create_new_parcel(customer_id, zone_id, receiver_name, receiver_phone,
                      delivery_address, weight, service_type, is_fragile, request: gr.Request):
    require_user(request, ('dispatcher',))
    if customer_id is None or zone_id is None:
        raise gr.Error('Select a customer and a shipping zone.')
    try:
        parcel = DispatchService.create_parcel(
            customer_id=positive_id(customer_id), zone_id=positive_id(zone_id),
            receiver_name=receiver_name, receiver_phone=receiver_phone,
            delivery_address=delivery_address, weight=weight,
            service_type=service_type, is_fragile=is_fragile)
    except ValueError as error:
        raise gr.Error(str(error)) from None
    gr.Info('Shipment created successfully!')
    return (f'Parcel ID: {parcel.parcel_id}\nTracking: {parcel.tracking_number}\n'
            f'Price: {parcel.price:.2f} EGP\nStatus: {parcel.current_status}')


def build_new_parcel():
    gr.Markdown('## Create a shipment\nEnter recipient details and get an instant shipping quote.')
    with gr.Accordion('Register a new customer', open=False):
        with gr.Row():
            name = gr.Textbox(label='Full name')
            phone = gr.Textbox(label='Phone number')
        with gr.Row():
            email = gr.Textbox(label='Email (optional)')
            address = gr.Textbox(label='Address')
        register = gr.Button('Register customer', variant='primary')
        registration = gr.Textbox(label='Registration result', interactive=False)
        register.click(create_customer, [name, phone, email, address], registration)

    refresh = gr.Button('↻ Load / refresh customers and zones')
    with gr.Row():
        with gr.Column(scale=3, elem_classes=['portal-panel']):
            gr.Markdown('### 01 / Shipment details')
            with gr.Row():
                customer_id = gr.Dropdown(choices=[], label='Customer')
                zone_id = gr.Dropdown(choices=[], label='Shipping zone')
            with gr.Row():
                receiver_name = gr.Textbox(label='Receiver name')
                receiver_phone = gr.Textbox(label='Receiver phone')
            delivery_address = gr.Textbox(label='Delivery address', lines=2)
            with gr.Row():
                weight = gr.Number(label='Weight (kg)', value=1)
                service_type = gr.Radio(['standard', 'express'], value='standard', label='Service type')
            is_fragile = gr.Checkbox(label='Fragile parcel')
        with gr.Column(scale=2, elem_classes=['portal-panel']):
            gr.Markdown('### 02 / Instant quote')
            gr.Markdown('Express delivery adds 50% to the standard shipping price.')
            price = gr.Textbox(label='Estimated shipping price', value='Select a zone', interactive=False, elem_id='shipping-quote')
            calculate = gr.Button('Recalculate price')
            create = gr.Button('Create shipment →', variant='primary')
            result = gr.Textbox(label='Shipment confirmation', lines=5, interactive=False)

    refresh.click(load_reference_data, [], [customer_id, zone_id])
    for component in (zone_id, weight, service_type):
        component.change(calculate_shipping, [zone_id, weight, service_type], price)
    calculate.click(calculate_shipping, [zone_id, weight, service_type], price)
    create.click(create_new_parcel, [customer_id, zone_id, receiver_name, receiver_phone,
                                    delivery_address, weight, service_type, is_fragile], result)
