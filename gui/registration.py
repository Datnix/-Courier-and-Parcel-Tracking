"""Public customer registration; existing Gradio authentication remains unchanged."""
import html
import logging
import re
import secrets

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from psycopg import IntegrityError
from database.connection import get_connection
from services.authentication_service import AuthenticationService

router = APIRouter()
logger = logging.getLogger(__name__)
COOKIE = 'courier_signup_csrf'


def validate_username(username):
    username = username.strip().lower()
    if not re.fullmatch(r'[a-z0-9_.-]{3,40}', username):
        raise ValueError('Username must be 3–40 letters, numbers, dots, underscores or hyphens.')
    return username


def register_customer(username, full_name, phone, email, address, password, confirm):
    username = validate_username(username)
    full_name, phone, email, address = (v.strip() for v in (full_name, phone, email, address))
    email = email.lower()
    if not (1 <= len(full_name) <= 150 and 1 <= len(address) <= 500):
        raise ValueError('Enter a valid name and address.')
    if not re.fullmatch(r'[+0-9 ()-]{5,20}', phone) or sum(c.isdigit() for c in phone) < 5:
        raise ValueError('Enter a valid phone number.')
    if email and (len(email) > 150 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email)):
        raise ValueError('Enter a valid email address or leave it blank.')
    if password != confirm:
        raise ValueError('Passwords do not match.')
    password_hash = AuthenticationService.hash_password(password)
    # One transaction: if either insert fails, neither record is saved.
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute('''INSERT INTO customers (full_name, phone, email, address)
                           VALUES (%s, %s, %s, %s) RETURNING customer_id''',
                        (full_name, phone, email or None, address))
            customer_id = cur.fetchone()[0]
            cur.execute('''INSERT INTO users (username, password_hash, full_name, role, customer_id)
                           VALUES (%s, %s, %s, 'customer', %s)''',
                        (username, password_hash, full_name, customer_id))


STYLE = '''
:root{color-scheme:light;font-family:Segoe UI,Arial,sans-serif;color:#15344f;background:#edf6fd}*{box-sizing:border-box}
body{margin:0;min-height:100dvh;display:grid;place-items:center;padding:24px 16px;background:radial-gradient(ellipse at 10% 15%,#c5ecff,transparent 50%),radial-gradient(ellipse at 90% 85%,#c9defa,transparent 48%),#edf6fd}
.card{width:min(100%,520px);padding:32px;border:1px solid #d3e7f5;border-radius:28px;background:#fff;box-shadow:0 24px 85px #164e7526;animation:enter .5s ease both;position:relative}
.brand{text-align:center}.mark{display:grid;place-items:center;margin:0 auto 14px;width:64px;height:64px;background:linear-gradient(145deg,#075985,#38bdf8);border-radius:20px;color:white;font-size:34px;box-shadow:0 12px 26px #0284c739;transition:transform .25s}.card:focus-within .mark{transform:rotate(-7deg) translateY(-3px)}
h1{font-size:26px;margin:8px 0}p{color:#526a82;line-height:1.5;font-size:14px;margin:8px 0 20px}form{display:grid;gap:12px}.row{display:grid;grid-template-columns:1fr 1fr;gap:12px}label{display:grid;gap:6px;font-size:13px;font-weight:650;min-width:0}
input{width:100%;min-width:0;border:1px solid #c5ddeb;border-radius:12px;background:#f4f9fe;color:#15344f;padding:11px 12px;font:inherit;font-size:16px;transition:box-shadow .2s,border .2s,background .2s}input:focus{outline:2px solid #38bdf8;outline-offset:1px;background:white;box-shadow:0 0 0 5px #38bdf820}
button,.cta{cursor:pointer;border:0;border-radius:13px;background:linear-gradient(110deg,#075985,#0284c7,#0e7490);color:white;font:inherit;font-weight:750;padding:14px;text-align:center;text-decoration:none;display:block;box-shadow:0 9px 24px #0284c72b;transition:transform .2s,box-shadow .2s}button:hover,.cta:hover{transform:translateY(-2px);box-shadow:0 12px 28px #0284c743}button:active,.cta:active{transform:scale(.97)}a{color:#0369a1;font-weight:700}.back{text-align:center;margin:18px 0 0}.error{background:#fff1f2;color:#991b1b;border:1px solid #fecdd3;padding:12px;border-radius:12px}.check{display:flex;align-items:center;gap:8px}.check input{width:18px;min-height:18px}.hint{font-size:12px;color:#526a82;margin:0}.badge{display:inline-block;background:#e0f2fe;color:#075985;border-radius:99px;padding:5px 11px;font-size:12px;font-weight:700}
@keyframes enter{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}@media(max-width:480px){.card{padding:22px}.row{grid-template-columns:1fr}}@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
'''


def page(content, status=200):
    return HTMLResponse(f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Create account | Courier &amp; Parcel Tracking</title><style>{STYLE}</style></head><body><main class="card">{content}</main></body></html>''', status_code=status, headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin','X-Frame-Options':'DENY'})


def form_page(error='', values=None, status=200):
    values = values or {}
    def val(name):
        return html.escape(values.get(name, ''), quote=True)
    token = secrets.token_urlsafe(32)
    err = f'<p class="error" role="alert">{html.escape(error)}</p>' if error else ''
    response = page(f'''<div class="brand"><div class="mark" aria-hidden="true">↗</div><span class="badge">CUSTOMER PORTAL</span><h1>Create your account</h1><p>Track your shipments in one place.</p></div>{err}
    <form method="post" action="/register"><input type="hidden" name="csrf" value="{token}">
    <label>Full name<input name="full_name" autocomplete="name" required maxlength="150" value="{val('full_name')}"></label>
    <label>Username<input name="username" autocomplete="username" required minlength="3" maxlength="40" pattern="[a-zA-Z0-9_.\\-]{{3,40}}" value="{val('username')}"></label>
    <div class="row"><label>Phone<input name="phone" type="tel" autocomplete="tel" required maxlength="20" value="{val('phone')}"></label><label>Email (optional)<input name="email" type="email" autocomplete="email" maxlength="150" value="{val('email')}"></label></div>
    <label>Address<input name="address" autocomplete="street-address" required maxlength="500" value="{val('address')}"></label>
    <label>Password<input id="pw" name="password" type="password" autocomplete="new-password" required minlength="12" maxlength="72"></label>
    <label>Confirm password<input id="confirm" name="confirm" type="password" autocomplete="new-password" required minlength="12" maxlength="72"></label>
    <label class="check"><input type="checkbox" id="show"> Show passwords</label><p class="hint">Use at least 12 characters.</p>
    <button type="submit">Create account →</button></form><p class="back">Already registered? <a href="/">Sign in</a></p>
    <script>const show=document.getElementById('show');show.addEventListener('change',()=>{{for(const id of ['pw','confirm'])document.getElementById(id).type=show.checked?'text':'password';}});</script>''', status)
    response.set_cookie(COOKIE, token, httponly=True, samesite='strict', path='/register', max_age=1800)
    return response


@router.get('/register', response_class=HTMLResponse)
def registration_form():
    return form_page()


@router.post('/register', response_class=HTMLResponse)
def submit_registration(request: Request, csrf: str = Form(...), username: str = Form(...), full_name: str = Form(...), phone: str = Form(...), email: str = Form(''), address: str = Form(...), password: str = Form(...), confirm: str = Form(...)):
    values = dict(username=username, full_name=full_name, phone=phone, email=email, address=address)
    cookie = request.cookies.get(COOKIE, '')
    if not cookie or not csrf or not secrets.compare_digest(cookie.encode(), csrf.encode()):
        return form_page('Session expired. Please try again.', values, 403)
    try:
        register_customer(username, full_name, phone, email, address, password, confirm)
    except ValueError as exc:
        return form_page(str(exc), values, 400)
    except IntegrityError:
        return form_page('Username or email is already in use. Try another.', values, 409)
    except Exception:
        logger.exception('Customer registration failed')
        return form_page('Registration is unavailable. Please try again.', values, 503)
    response = page('''<div class="brand"><div class="mark" aria-hidden="true">✓</div><h1>Account created</h1><p>Your customer account is ready. Sign in with your new username and password.</p></div><a class="cta" href="/">Continue to sign in →</a>''')
    response.delete_cookie(COOKIE, path='/register')
    return response


# Staff provisioning is available only inside the authenticated dispatcher portal.
import gradio as gr
from gui.login import require_user, positive_id


def list_unlinked_couriers(request: gr.Request):
    require_user(request, ('dispatcher',))
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute('''SELECT c.courier_id, c.full_name FROM couriers c
                           WHERE c.is_active AND NOT EXISTS
                           (SELECT 1 FROM users u WHERE u.courier_id = c.courier_id)
                           ORDER BY c.full_name, c.courier_id''')
            return [[row[0], row[1]] for row in cur.fetchall()]


def create_staff(username, full_name, role, courier_id, password, confirm, request: gr.Request):
    require_user(request, ('dispatcher',))
    try:
        username = validate_username(username)
        full_name = (full_name or "").strip()
        if role == 'dispatcher' and (not full_name or len(full_name) > 150):
            raise ValueError('Enter a valid full name.')
        if password != confirm:
            raise ValueError('Passwords do not match.')
        if role not in ('courier', 'dispatcher'):
            raise ValueError('Invalid role.')
        linked_id = positive_id(courier_id) if role == 'courier' else None
        if linked_id is not None:
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute('SELECT full_name FROM couriers WHERE courier_id = %s AND is_active', (linked_id,))
                    row = cur.fetchone()
                    if not row:
                        raise ValueError('Active courier not found.')
                    full_name = row[0]
        AuthenticationService.create_user(username=username, password=password,
            full_name=full_name, role=role, courier_id=linked_id)
    except ValueError as exc:
        raise gr.Error(str(exc)) from None
    except IntegrityError:
        raise gr.Error('Username or courier account is already in use.') from None
    return f'Account created: {username} ({role})', '', ''


def build_staff_accounts():
    gr.Markdown('## Staff accounts')
    gr.Markdown('Dispatcher access only. Create staff sign-in credentials for an existing courier or another dispatcher.')
    role = gr.Radio(['courier', 'dispatcher'], value='courier', label='Account role')
    username = gr.Textbox(label='Username')
    name = gr.Textbox(label='Full name (for dispatcher accounts)', visible=False)
    with gr.Group(visible=True) as courier_group:
        refresh = gr.Button('Find couriers without an account')
        table = gr.Dataframe(headers=['Courier ID', 'Name'], interactive=False)
        courier_id = gr.Number(label='Courier ID', precision=0)
        refresh.click(list_unlinked_couriers, inputs=[], outputs=table)
    with gr.Row():
        password = gr.Textbox(label='Password', type='password')
        confirm = gr.Textbox(label='Confirm password', type='password')
    create = gr.Button('Create staff account', variant='primary')
    result = gr.Textbox(label='Result', interactive=False)
    role.change(lambda value: (gr.update(visible=value=='courier'), gr.update(visible=value=='dispatcher')), inputs=role, outputs=[courier_group, name])
    create.click(create_staff, inputs=[username, name, role, courier_id, password, confirm], outputs=[result, password, confirm])
