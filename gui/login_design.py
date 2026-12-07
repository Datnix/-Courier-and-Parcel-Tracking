from math import sin, cos, pi


def login_message():
    """Decorate Gradio's native login without replacing its authentication."""
    dots = []
    for i in range(100):
        angle = i * pi * (3 - 5 ** .5)
        distance = 60 + (i * 43 % 145)
        x, y = round(cos(angle) * distance), round(sin(angle) * distance)
        dots.append(f'<i style="--dx:{x}px;--dy:{y}px;--delay:{i % 11 * 13}ms;--size:{3+i%4}px"></i>')
    return '''<style>
    html:has(.courier-login-brand),body:has(.courier-login-brand){
      background:radial-gradient(ellipse at 18% 18%,#cbeeff 0%,transparent 45%),radial-gradient(ellipse at 82% 80%,#c6e2fb 0%,transparent 45%),#edf6fd!important;color-scheme:light;
    }
    .wrap:has(.courier-login-brand){
      display:flex!important;align-items:center!important;justify-content:center!important;
      min-height:100dvh!important;padding:32px 16px!important;width:100%!important;
      box-sizing:border-box!important;margin:0!important;
      background:radial-gradient(ellipse at 18% 18%,#cbeeff 0%,transparent 45%),radial-gradient(ellipse at 82% 80%,#c6e2fb 0%,transparent 45%),#edf6fd!important;
      --body-text-color:#15344f;--body-text-color-subdued:#4b6982;
      --background-fill-primary:#fff;--background-fill-secondary:#f0f7fd;
      --block-background-fill:#fff;--block-border-color:#d2e4f1;
      --input-background-fill:#f5faff;--input-border-color:#c5ddeb;
      --input-border-color-focus:#0284c7;--input-background-fill-focus:#fff;
      --input-placeholder-color:#6b8196;--button-primary-text-color:#fff;
      --button-primary-background-fill:#0369a1;
    }
    .wrap:has(.courier-login-brand)>div{
      position:relative!important;width:min(100%,440px)!important;min-width:0!important;
      max-width:440px!important;box-sizing:border-box!important;overflow:visible!important;
      padding:30px!important;border:1px solid #d3e7f5!important;border-radius:28px!important;
      background:rgba(255,255,255,.97)!important;box-shadow:0 24px 85px #164e7526!important;
      animation:courier-login-enter .45s cubic-bezier(.2,.75,.2,1) both;
    }
    .wrap:has(.courier-login-brand) h2{color:#15344f!important;font-size:26px!important;text-align:center!important;font-weight:800!important;margin:0!important;}
    .wrap:has(.courier-login-brand) .auth{overflow:visible!important;text-align:center!important;color:#4b6982!important;}
    .courier-login-brand{display:block;position:relative;isolation:isolate;padding:8px 0 14px;}
    .courier-login-icon{display:grid;place-items:center;width:76px;height:76px;margin:0 auto 16px;border-radius:24px;background:linear-gradient(145deg,#075985,#38bdf8);color:#fff;box-shadow:0 12px 26px #0284c739;position:relative;z-index:2;transition:transform .3s ease,box-shadow .3s ease;}
    .courier-login-icon svg{width:42px;height:42px;}
    .courier-login-name{display:block;color:#163855;font-size:19px;font-weight:800;letter-spacing:-.3px;}
    .courier-login-sub{display:block;color:#52718b;font-size:12px;margin-top:5px;}
    .courier-dots{position:absolute;z-index:1;top:46px;left:50%;width:0;height:0;pointer-events:none;}
    .courier-dots i{display:block;position:absolute;width:var(--size);height:var(--size);border-radius:50%;background:#38bdf8;opacity:0;transform:translate(0,0);pointer-events:none;}
    .courier-dots i:nth-child(3n){background:#6366f1;}.courier-dots i:nth-child(4n){background:#14b8a6;}
    .wrap:has(.courier-login-brand):has(input:focus,textarea:focus) .courier-login-icon{transform:translateY(-3px) rotate(-5deg);box-shadow:0 14px 32px #0284c750;}
    .wrap:has(.courier-login-brand):has(input:focus,textarea:focus) .courier-dots i{animation:courier-burst 1.05s var(--delay) cubic-bezier(.16,.7,.25,1) both;}
    .wrap:has(.courier-login-brand):has(input[type=password]:focus) .courier-dots i{animation-name:courier-password-burst;}
    .wrap:has(.courier-login-brand) label,.wrap:has(.courier-login-brand) label span{color:#234661!important;font-weight:650!important;}
    .wrap:has(.courier-login-brand) :is(input,textarea){color:#15344f!important;background:#f4f9fe!important;border:1px solid #c5ddeb!important;border-radius:12px!important;min-height:46px!important;padding:10px 13px!important;transition:box-shadow .25s,border-color .25s,background .25s;}
    .wrap:has(.courier-login-brand) :is(input,textarea):focus{outline:2px solid #38bdf8!important;outline-offset:1px;background:white!important;box-shadow:0 0 0 5px #38bdf820!important;}
    .wrap:has(.courier-login-brand) button.primary{color:white!important;background:linear-gradient(110deg,#075985,#0284c7,#0e7490)!important;border:0!important;border-radius:13px!important;min-height:48px!important;font-weight:750!important;box-shadow:0 9px 24px #0284c72b;transition:transform .18s,box-shadow .18s;}
    .wrap:has(.courier-login-brand) button.primary:hover{transform:translateY(-2px);box-shadow:0 12px 28px #0284c743;}
    .wrap:has(.courier-login-brand) button.primary:active{transform:scale(.97);}
    .wrap:has(.courier-login-brand) .creds{color:#b91c1c!important;background:#fff1f2!important;border-radius:10px;padding:8px;}
    @keyframes courier-login-enter{from{opacity:0;transform:translateY(14px) scale(.98)}to{opacity:1;transform:none}}
    @keyframes courier-burst{0%{opacity:0;transform:translate(0,0) scale(.3)}25%{opacity:.85}80%{opacity:.55}100%{opacity:0;transform:translate(var(--dx),var(--dy)) scale(.7)}}
    @keyframes courier-password-burst{0%{opacity:0;transform:translate(0,0) scale(.4)}30%{opacity:.9}100%{opacity:0;transform:translate(var(--dx),var(--dy)) scale(.65)}}
    @media(max-width:500px){.wrap:has(.courier-login-brand)>div{padding:20px!important;}.courier-dots{display:none;}}
    @media(prefers-reduced-motion:reduce){.wrap:has(.courier-login-brand) *,.wrap:has(.courier-login-brand)>div{animation:none!important;transition:none!important;}}
    </style><span class="courier-login-brand"><span class="courier-dots" aria-hidden="true">''' + ''.join(dots) + '''</span><span class="courier-login-icon" aria-hidden="true"><svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m8 15 16-8 16 8v18l-16 8-16-8zM8 15l16 8 16-8M24 23v18M16 11l16 8v7"/><path d="m30 31 3 3 5-6"/></svg></span><span class="courier-login-name">Courier &amp; Parcel Tracking</span><span class="courier-login-sub">Sign in to your workspace</span><a href="/register" style="display:inline-block;margin-top:14px;padding:9px 16px;border:1px solid #b6d9ed;border-radius:10px;background:#eff8ff;color:#075985;font-weight:700;text-decoration:none">Create an account ↗</a></span>'''
