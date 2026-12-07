import gradio as gr

from services.dispatch_service import DispatchService

from gui.login import require_user, positive_id


def load_pending_parcels(request: gr.Request):

    require_user(request, ("dispatcher",))

    parcels = DispatchService.get_pending_parcels()

    return [
        [
            parcel.parcel_id,
            parcel.tracking_number,
            parcel.zone_id,
            str(parcel.weight),
            parcel.service_type,
            parcel.current_status,
        ]
        for parcel in parcels
    ]


def load_available_couriers(zone_id, request: gr.Request):

    require_user(request, ("dispatcher",))

    couriers = DispatchService.get_available_couriers(positive_id(zone_id))

    return [
        [
            courier["courier_id"],
            courier["name"],
            courier["active_parcels"],
            courier["available_capacity"],
        ]
        for courier in couriers
    ]


def manual_assign(parcel_id, courier_id, request: gr.Request):

    require_user(request, ("dispatcher",))

    try:
        parcel = DispatchService.assign_courier(
            positive_id(parcel_id), positive_id(courier_id)
        )

        return (
            "Courier Assigned Successfully!\n"
            f"Parcel: {parcel.tracking_number}\n"
            f"Courier ID: {parcel.courier_id}"
        )

    except ValueError as error:
        raise gr.Error(str(error)) from None


def automatic_assign(parcel_id, request: gr.Request):

    require_user(request, ("dispatcher",))

    try:
        parcel = DispatchService.auto_assign_courier(positive_id(parcel_id))

        return (
            "Automatic Assignment Successful!\n"
            f"Parcel: {parcel.tracking_number}\n"
            f"Courier ID: {parcel.courier_id}"
        )

    except ValueError as error:
        raise gr.Error(str(error)) from None


def build_dispatch():

    gr.Markdown("## Dispatch Management")

    refresh_button = gr.Button("Load Pending Parcels")

    pending_table = gr.Dataframe(
        headers=[
            "Parcel ID",
            "Tracking Number",
            "Zone ID",
            "Weight",
            "Service Type",
            "Status",
        ],
        interactive=False,
    )

    refresh_button.click(fn=load_pending_parcels, inputs=[], outputs=pending_table)

    gr.Markdown("### Available Couriers")

    zone_id = gr.Number(label="Zone ID", precision=0)

    load_button = gr.Button("Find Available Couriers")

    couriers_table = gr.Dataframe(
        headers=["Courier ID", "Name", "Active Parcels", "Available Capacity"],
        interactive=False,
    )

    load_button.click(
        fn=load_available_couriers, inputs=zone_id, outputs=couriers_table
    )

    gr.Markdown("### Assign Parcel")

    with gr.Row():
        parcel_id = gr.Number(label="Parcel ID", precision=0)

        courier_id = gr.Number(label="Courier ID", precision=0)

    with gr.Row():
        manual_button = gr.Button("Manual Assignment")

        auto_button = gr.Button("Automatic Assignment", variant="primary")

    result = gr.Textbox(label="Assignment Result", lines=4, interactive=False)

    manual_button.click(
        fn=manual_assign, inputs=[parcel_id, courier_id], outputs=result
    ).then(fn=load_pending_parcels, inputs=[], outputs=pending_table)

    auto_button.click(fn=automatic_assign, inputs=parcel_id, outputs=result).then(
        fn=load_pending_parcels, inputs=[], outputs=pending_table
    )
