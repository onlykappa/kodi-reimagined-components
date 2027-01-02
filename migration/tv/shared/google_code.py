

# ---- added by the TV version (migration/tv/shared/google_code.py) ---------------------------------------------------------------------------------------
# On a PC or a phone Google opens in the browser of the same device and comes back to 127.0.0.1. A TV has no browser: Google's sign-in for TVs gives a code to type on any
# phone or computer (https://developers.google.com/identity/protocols/oauth2/limited-input-device). It needs a client of the kind "TVs and Limited Input devices".
DEVICE = 'https://oauth2.googleapis.com/device/code'
GRANT = 'urn:ietf:params:oauth:grant-type:device_code'
PAGE = 'https://www.google.com/device'


def create_pin(provider_name='googledrive', cfg=None, now=time.time, path=None, post=None):
    cfg = cfg or config()
    if cfg is None:
        raise ConfigError('Google Drive sign-in is not configured in this build.')
    try:
        status, answer = (post or _post)(DEVICE, {'client_id': cfg[0], 'scope': SCOPE})
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise NoAnswer('Google did not answer (%s)' % type(error).__name__)
    if status >= 500:
        raise NoAnswer('Google is in trouble (HTTP %s)' % status)
    if status != 200 or not answer.get('user_code') or not answer.get('device_code'):
        raise Refused('Google did not give a code (HTTP %s %s)' % (status, str(answer.get('error') or '')[:40]))
    pin, wait, lasts = b64url(secrets.token_bytes(6)), max(5, int(answer.get('interval') or 5)), min(int(answer.get('expires_in') or 1800), 1800)
    with LOCK:
        for old in [k for k, v in SESSIONS.items() if now() > v['ends']]:
            SESSIONS.pop(old)
        SESSIONS[pin] = {'device': answer['device_code'], 'wait': wait, 'next': now() + wait, 'ends': now() + lasts}
    log('Google gave a code for the TV')
    return {'pin': pin, 'password': '', 'expires_in': lasts, 'provider': provider_name, 'user_code': answer['user_code'], 'url': answer.get('verification_url') or PAGE}


def fetch(pin_info, cfg=None, post=None, now=time.time, path=None):
    """{} while the person has not finished, else the tokens. Raises when Google refused or the code ran out. A moment without a connection does not end the sign-in: the code stays good."""
    with LOCK:
        session = SESSIONS.get(pin_info.get('pin'))
    if session is None:
        raise RuntimeError('This sign-in is not open any more')
    if now() < session['next']:
        return {}
    session['next'] = now() + session['wait']
    cfg = cfg or config()
    try:
        status, answer = (post or _post)(TOKEN, {'grant_type': GRANT, 'device_code': session['device'], 'client_id': cfg[0], 'client_secret': cfg[1]})
    except (OSError, http.client.HTTPException, ValueError):
        return {}
    error = str(answer.get('error') or '')
    if status != 200 and (error in ('authorization_pending', 'slow_down') or status >= 500):
        if error == 'slow_down':
            session['wait'] += 5
            session['next'] = now() + session['wait']
        return {}
    with LOCK:
        SESSIONS.pop(pin_info.get('pin'), None)
    if error in ('access_denied', 'expired_token'):
        raise Stopped('Google sign-in stopped (%s)' % error)
    if status != 200 or not answer.get('access_token') or not answer.get('refresh_token'):
        raise Refused('Google did not give the sign-in tokens (HTTP %s %s)' % (status, error[:40]))
    state, mine = load_state(path), fingerprint(answer['refresh_token'])
    state['tokens'] = ([mine] + [t for t in state.get('tokens') or [] if t != mine])[:8]
    save_state(state, path)
    log('signed in')
    return {'access_token': answer['access_token'], 'refresh_token': answer['refresh_token'], 'expires_in': int(answer.get('expires_in') or 3600),
            'token_type': answer.get('token_type') or 'Bearer', 'scope': answer.get('scope') or ''}
