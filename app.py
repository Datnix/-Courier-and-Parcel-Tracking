from pathlib import Path
from inspect import signature
import gradio as gr
from fastapi import FastAPI
import uvicorn
import webbrowser
from threading import Timer
from gui.registration import router as registration_router, build_staff_accounts

from gui.login import authenticate, require_user
from gui.login_design import login_message
from gui.dashboard import build_dashboard, get_dashboard_data
from gui.new_parcel import build_new_parcel
from gui.dispatch import build_dispatch
from gui.tracking import build_tracking
from gui.analytics import build_analytics, refresh_analytics

CSS = (Path(__file__).parent / "gui" / "styles.css").read_text(encoding="utf-8")
THEME = gr.themes.Soft(
    primary_hue="sky",
    secondary_hue="teal",
    neutral_hue="slate",
    radius_size="lg",
    font=["Segoe UI", "Arial", "sans-serif"],
)
# Keep the workspace readable even when the browser uses dark mode.
palette = {
    "body_background_fill": "#edf4fa",
    "body_text_color": "#152c46",
    "body_text_color_subdued": "#526a82",
    "background_fill_primary": "#ffffff",
    "background_fill_secondary": "#f2f7fc",
    "border_color_primary": "#d5e2ed",
    "block_background_fill": "#ffffff",
    "block_border_color": "#d5e2ed",
    "block_label_background_fill": "#ffffff",
    "block_label_text_color": "#304c66",
    "block_title_text_color": "#304c66",
    "panel_background_fill": "#ffffff",
    "input_background_fill": "#f7fbff",
    "input_background_fill_focus": "#ffffff",
    "input_background_fill_hover": "#f2f8fd",
    "input_border_color": "#cbdde9",
    "input_border_color_focus": "#0284c7",
    "input_placeholder_color": "#60768a",
    "table_text_color": "#152c46",
    "table_even_background_fill": "#ffffff",
    "table_odd_background_fill": "#f0f7fc",
    "table_border_color": "#d5e2ed",
    "table_row_focus": "#dbeafe",
    "checkbox_label_text_color": "#152c46",
    "checkbox_label_background_fill": "#ffffff",
    "checkbox_label_background_fill_selected": "#e0f2fe",
    "checkbox_label_text_color_selected": "#075985",
    "checkbox_background_color": "#ffffff",
    "checkbox_border_color": "#8daac2",
    "button_primary_background_fill": "#0369a1",
    "button_primary_text_color": "#ffffff",
    "button_primary_background_fill_hover": "#075985",
    "button_primary_text_color_hover": "#ffffff",
    "button_secondary_background_fill": "#eaf5fd",
    "button_secondary_text_color": "#075985",
    "button_secondary_background_fill_hover": "#d9effe",
    "button_secondary_text_color_hover": "#075985",
    "error_background_fill": "#fff1f2",
    "error_text_color": "#991b1b",
    "error_border_color": "#fecdd3",
}
accepted = signature(THEME.set).parameters
THEME.set(
    **{
        k: v
        for name, v in palette.items()
        for k in (name, name + "_dark")
        if k in accepted
    }
)
GRADIO_MAJOR = int(gr.__version__.split(".")[0])


def create_app():
    options = {"title": "Courier and Parcel Tracking | Logistics Portal"}
    if GRADIO_MAJOR < 6:
        options.update(theme=THEME, css=CSS)

    with gr.Blocks(**options) as app:
        with gr.Row(elem_id="portal-topbar"):
            gr.HTML("""<div class="brand"><div class="brand-mark">↗</div>
                <div><div class="brand-name">Courier &amp; Parcel Tracking</div>
                <div class="brand-caption">LOGISTICS MANAGEMENT SYSTEM</div></div></div>""")
            logout = gr.Button(
                "Sign out ↗", link="/logout", scale=0, elem_id="logout-button"
            )

        with gr.Row(elem_id="portal-hero"):
            with gr.Column(scale=3, min_width=240):
                gr.HTML("""<div class="hero-copy"><div class="hero-eyebrow">OPERATIONS / WORKSPACE</div>
                    <h1>Every parcel. Every mile.</h1>
                    <p>Manage dispatch, track deliveries and monitor logistics performance.</p></div>""")
            with gr.Column(scale=1, min_width=180):
                welcome_message = gr.Textbox(
                    label="Signed in as", interactive=False, elem_id="user-card"
                )

        with gr.Tabs(selected="tracking", elem_id="portal-tabs") as tabs:
            with gr.Tab("Overview", id="dashboard", visible=False) as dashboard_tab:
                cards, plot, table = build_dashboard()
            with gr.Tab("New shipment", id="new", visible=False) as new_parcel_tab:
                build_new_parcel()
            with gr.Tab("Dispatch board", id="dispatch", visible=False) as dispatch_tab:
                build_dispatch()
            with gr.Tab("Track & deliver", id="tracking"):
                courier_controls = build_tracking()
            with gr.Tab(
                "Data Analytics", id="analytics", visible=False
            ) as analytics_tab:
                analytics_inputs, analytics_outputs = build_analytics()

            with gr.Tab("Staff accounts", id="staff", visible=False) as staff_tab:
                build_staff_accounts()

            analytics_tab.select(
                refresh_analytics, inputs=analytics_inputs, outputs=analytics_outputs
            )

        def setup_interface(request: gr.Request):
            user = require_user(request)
            role = user["role"]
            can_view = role in ("dispatcher", "courier")
            data = get_dashboard_data(request) if can_view else ("", None, [])
            return (
                f"{user['full_name']} | {role.title()}",
                gr.update(visible=can_view),
                gr.update(visible=role == "dispatcher"),
                gr.update(visible=role == "dispatcher"),
                gr.update(visible=role == "courier"),
                gr.update(visible=role == "dispatcher"),
                gr.update(visible=role == "dispatcher"),
                gr.update(selected="dashboard" if can_view else "tracking"),
                *data,
            )

        app.load(
            setup_interface,
            inputs=[],
            outputs=[
                welcome_message,
                dashboard_tab,
                new_parcel_tab,
                dispatch_tab,
                courier_controls,
                analytics_tab,
                staff_tab,
                tabs,
                cards,
                plot,
                table,
            ],
        )

    return app


def create_server():
    server = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    # Register the public signup routes before mounting Gradio at the root.
    server.include_router(registration_router)
    options = dict(path="/", auth=authenticate, auth_message=login_message())
    supported = signature(gr.mount_gradio_app).parameters
    for name, value in dict(
        server_name="127.0.0.1",
        server_port=7860,
        footer_links=[],
        show_error=False,
        theme=THEME,
        css=CSS,
    ).items():
        if name in supported:
            options[name] = value
    return gr.mount_gradio_app(server, create_app(), **options)


if __name__ == "__main__":
    Timer(1.5, lambda: webbrowser.open("http://127.0.0.1:7860/")).start()
    uvicorn.run(create_server(), host="127.0.0.1", port=7860)
