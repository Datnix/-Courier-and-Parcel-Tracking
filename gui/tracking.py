import gradio as gr

from database.connection import get_connection

from repositories.parcel_repository import ParcelRepository

from services.tracking_service import TrackingService

from gui.login import require_user, positive_id


def search_parcel(tracking_number, request: gr.Request):

    user = require_user(request, ("dispatcher", "courier", "customer"))

    with get_connection() as conn:
        repository = ParcelRepository(conn)

        parcel = repository.get_by_tracking(tracking_number.strip().upper())

        if parcel is None:
            return "Parcel unavailable!", [], []

        if user["role"] == "customer":
            if parcel.customer_id != user["customer_id"]:
                return "Parcel unavailable!", [], []

        elif user["role"] == "courier":
            if parcel.courier_id != user["courier_id"]:
                return "Parcel unavailable!", [], []

        history = repository.get_history(parcel.parcel_id)

        attempts = repository.get_delivery_attempts(parcel.parcel_id)

    details = (
        f"Parcel ID: {parcel.parcel_id}\n"
        f"Tracking Number: {parcel.tracking_number}\n"
        f"Current Status: {parcel.current_status}\n"
        f"Weight: {parcel.weight} KG\n"
        f"Price: {parcel.price} EGP\n"
        f"Service Type: {parcel.service_type}\n"
        f"Fragile: {parcel.is_fragile}"
    )

    history_table = [[entry.status, str(entry.status_time)] for entry in history]

    attempts_table = [
        [
            attempt["attempt_number"],
            "Successful" if attempt["is_successful"] else "Failed",
            str(attempt["attempt_time"]),
        ]
        for attempt in attempts
    ]

    return details, history_table, attempts_table


def change_status(parcel_id, new_status, notes, request: gr.Request):

    user = require_user(request, ("courier",))

    try:
        parcel = TrackingService.update_status(
            parcel_id=positive_id(parcel_id),
            courier_id=user["courier_id"],
            new_status=new_status,
            notes=notes,
        )

        return f"Status Updated Successfully!\nCurrent Status: {parcel.current_status}"

    except ValueError as error:
        raise gr.Error(str(error)) from None


def delivery_attempt(
    parcel_id, is_successful, signature, failure_reason, request: gr.Request
):

    user = require_user(request, ("courier",))

    try:
        result = TrackingService.record_delivery_attempt(
            parcel_id=positive_id(parcel_id),
            courier_id=user["courier_id"],
            is_successful=is_successful,
            signature=signature,
            failure_reason=failure_reason,
        )

        return (
            "Delivery Attempt Recorded!\n"
            f"Attempt: {result['attempt_number']}\n"
            f"Successful: {result['is_successful']}\n"
            f"Current Status: {result['current_status']}"
        )

    except ValueError as error:
        raise gr.Error(str(error)) from None


def build_tracking():

    gr.Markdown("## Track Your Parcel")

    tracking_number = gr.Textbox(
        label="Tracking Number", placeholder="Enter tracking number"
    )

    search_button = gr.Button("Track Parcel", variant="primary")

    details = gr.Textbox(label="Parcel Details", lines=8, interactive=False)

    gr.Markdown("### Status History")

    history_table = gr.Dataframe(headers=["Status", "Timestamp"], interactive=False)

    gr.Markdown("### Delivery Attempts")

    attempts_table = gr.Dataframe(
        headers=["Attempt Number", "Result", "Timestamp"], interactive=False
    )

    search_button.click(
        fn=search_parcel,
        inputs=tracking_number,
        outputs=[details, history_table, attempts_table],
    )

    with gr.Group(visible=False) as courier_controls:
        gr.Markdown("## Update Parcel Status")

        parcel_id = gr.Number(label="Parcel ID", precision=0)

        new_status = gr.Radio(
            choices=["picked", "in_transit"], value="picked", label="New Status"
        )

        notes = gr.Textbox(label="Notes")

        update_button = gr.Button("Update Status")

        update_result = gr.Textbox(label="Update Result", interactive=False)

        update_button.click(
            fn=change_status,
            inputs=[parcel_id, new_status, notes],
            outputs=update_result,
        )

        gr.Markdown("## Record Delivery Attempt")

        attempt_parcel_id = gr.Number(label="Parcel ID", precision=0)

        successful = gr.Checkbox(label="Successful Delivery")

        signature = gr.Textbox(label="Receiver Signature / Confirmation")

        failure_reason = gr.Textbox(label="Failure Reason")

        attempt_button = gr.Button("Record Delivery Attempt", variant="primary")

        attempt_result = gr.Textbox(label="Delivery Result", lines=4, interactive=False)

        attempt_button.click(
            fn=delivery_attempt,
            inputs=[attempt_parcel_id, successful, signature, failure_reason],
            outputs=attempt_result,
        )

    return courier_controls
