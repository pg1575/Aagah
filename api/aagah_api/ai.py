"""The AI planner: Claude reads a trip described in plain words, the rules planner makes the plan, and Claude
explains it and answers questions about it.

Claude never invents the weather, warnings or places: it only turns words into planner settings, and writes
from the plan and the data tools here. No Instamart (Swiggy) data is ever sent to it.
Switched off when ANTHROPIC_API_KEY is not set.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from . import geo, live, planner
from .auth import current_user
from .config import settings

router = APIRouter(prefix='/api/ai')
log = logging.getLogger('aagah.ai')
_used: dict[str, list[float]] = {}

INTERESTS = ['nature', 'heritage', 'spiritual', 'museum', 'garden']

RULES = (
    'You are the trip assistant inside Aagah, a safety-first travel app for India. Facts about weather, warnings, '
    'routes, places and help come only from the data you are given or the tools; never make up figures, '
    'forecasts, warnings, opening hours, prices or phone numbers. If the data does not say, say so plainly. '
    'For anything urgent, tell the traveller to call 112. Write in plain, warm, short sentences, no headings, '
    'no emoji, no markdown tables. Answer in the language the traveller wrote in (English or Hindi).'
)

TRIP_TOOL = {
    'name': 'set_trip',
    'description': 'Record the trip the traveller described, as settings for the planner.',
    'input_schema': {
        'type': 'object',
        'properties': {
            'destination': {'type': 'string', 'description': 'Place, town, district or PIN code they are going to, '
                                                             'as they would search for it, e.g. "Gangtok".'},
            'origin': {'type': ['string', 'null'], 'description': 'Where they start, if said.'},
            'start': {'type': ['string', 'null'], 'description': 'First day, YYYY-MM-DD. Resolve words like '
                                                                '"next Friday" or "mid-March" from today\'s date.'},
            'days': {'type': 'integer', 'minimum': 1, 'maximum': 30},
            'adults': {'type': 'integer', 'minimum': 0, 'maximum': 20},
            'children': {'type': 'integer', 'minimum': 0, 'maximum': 20},
            'seniors': {'type': 'integer', 'minimum': 0, 'maximum': 20, 'description': 'People over 60.'},
            'mode': {'type': 'string', 'enum': ['road', 'train', 'flight']},
            'interests': {'type': 'array', 'items': {'type': 'string', 'enum': INTERESTS}},
            'pace': {'type': 'string', 'enum': ['relaxed', 'balanced', 'packed']},
            'max_altitude_m': {'type': ['integer', 'null'], 'description': 'Highest altitude they will go to, if said.'},
            'assumed': {'type': 'array', 'items': {'type': 'string'},
                        'description': 'Short notes on anything you had to assume, e.g. "2 adults".'},
        },
        'required': ['destination', 'days', 'adults', 'children', 'seniors', 'mode', 'interests', 'pace', 'assumed'],
    },
}

ASK_TOOLS = [
    {'name': 'help_nearby', 'description': 'Hospitals, clinics, pharmacies, police and fire stations nearest a point.',
     'input_schema': {'type': 'object', 'properties': {'lat': {'type': 'number'}, 'lon': {'type': 'number'}},
                      'required': ['lat', 'lon']}},
    {'name': 'places_nearby', 'description': 'Well-known places to visit near a point, optionally of one kind.',
     'input_schema': {'type': 'object', 'properties': {
         'lat': {'type': 'number'}, 'lon': {'type': 'number'},
         'kind': {'type': ['string', 'null'], 'enum': ['nature', 'heritage', 'spiritual', 'museum', 'garden', None]}},
         'required': ['lat', 'lon']}},
    {'name': 'warnings_at', 'description': 'Official warnings (NDMA SACHET) in force at a point right now.',
     'input_schema': {'type': 'object', 'properties': {'lat': {'type': 'number'}, 'lon': {'type': 'number'}},
                      'required': ['lat', 'lon']}},
]


def enabled() -> bool:
    return bool(settings.anthropic_api_key)


def _limit(request: Request) -> None:
    u = current_user(request)
    key = f'u{u.id}' if u else f'ip{request.client.host if request.client else "-"}'
    t = time.time()
    recent = [x for x in _used.get(key, []) if t - x < 86400]
    cap = settings.ai_daily_limit if u else max(3, settings.ai_daily_limit // 4)
    if len(recent) >= cap:
        raise HTTPException(429, 'You have used the AI planner a lot today. The form planner still works.')
    _used[key] = recent + [t]


# usage since the server started, for the operations page (cost = tokens x the model's price)
USAGE = {'calls': 0, 'errors': 0, 'input_tokens': 0, 'output_tokens': 0, 'since': time.time()}


async def claude(messages: list[dict], system: str, tools: list[dict] | None = None,
                 tool_choice: dict | None = None, max_tokens: int = 900) -> dict:
    """One call to the Messages API. Kept as a single function so tests can replace it."""
    body: dict = {'model': settings.ai_model, 'max_tokens': max_tokens, 'system': system, 'messages': messages}
    if tools:
        body['tools'] = tools
    if tool_choice:
        body['tool_choice'] = tool_choice
    r = await live.http().post(f'{settings.ai_url}/v1/messages', json=body, timeout=60, headers={
        'x-api-key': settings.anthropic_api_key, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'})
    USAGE['calls'] += 1
    if r.status_code != 200:
        USAGE['errors'] += 1
        log.error('Claude API %s: %s', r.status_code, r.text[:300])
        raise HTTPException(503, 'The AI planner is not available right now. The form below still works.')
    j = r.json()
    u = j.get('usage') or {}
    USAGE['input_tokens'] += int(u.get('input_tokens') or 0)
    USAGE['output_tokens'] += int(u.get('output_tokens') or 0)
    return j


def _text(resp: dict) -> str:
    return ' '.join(b.get('text', '') for b in resp.get('content', []) if b.get('type') == 'text').strip()


def _find(query: str | None) -> tuple[str, str] | None:
    """A planner reference and a label for what the traveller named, using the app's own search."""
    if not query:
        return None
    hits = geo.search(query, 6)
    if not hits:
        return None
    rank = {'place': 0, 'town': 1, 'district': 2, 'pin': 3}
    h = sorted(hits[:4], key=lambda h: (h['label'].lower() != query.lower().split(',')[0].strip(), rank.get(h['kind'], 9)))[0]
    return h['ref'], f"{h['label']}, {h['sub']}"


def plan_digest(plan: dict) -> dict:
    """The parts of a plan Claude needs, kept small."""
    s = plan.get('signals', {})
    return {
        'destination': {k: plan['destination'].get(k) for k in ('name', 'district', 'state', 'elevation', 'lat', 'lon')},
        'origin': (plan.get('origin') or {}).get('name'),
        'start': plan.get('start'), 'end': plan.get('end'),
        'group': {k: (plan.get('request') or {}).get(k) for k in ('adults', 'children', 'seniors', 'mode', 'pace')},
        'risk_level': s.get('level'), 'notes': [n['text'] for n in s.get('notes', [])],
        'forecast': [{k: d.get(k) for k in ('date', 'tmax', 'tmin', 'rain_mm', 'flags')} for d in plan.get('forecast', [])],
        'warnings': [a.get('headline') or a.get('event') for a in plan.get('alerts', [])][:6],
        'days': [{'day': d['day'], 'date': d.get('date'), 'title': d.get('title'),
                  'stops': [x['name'] for x in d.get('stops', [])], 'notes': d.get('notes', [])} for d in plan.get('days', [])],
        'route': {k: (plan.get('route') or {}).get(k) for k in ('distance_km', 'duration_h', 'hill_km', 'wet_km', 'notes')}
        if plan.get('route') else None,
        'packing': plan.get('packing', [])[:30],
        'trip_kit': [i['name'] for i in (plan.get('kit') or {}).get('items', [])],
    }


class AiPlanIn(BaseModel):
    text: str = Field(min_length=8, max_length=1200)


@router.get('/status')
def status():
    return {'enabled': enabled(), 'model': settings.ai_model if enabled() else None}


@router.post('/plan')
async def ai_plan(body: AiPlanIn, request: Request):
    if not enabled():
        raise HTTPException(503, 'The AI planner is switched off on this server.')
    _limit(request)
    today = dt.date.today()
    resp = await claude([{'role': 'user', 'content': body.text}], tools=[TRIP_TOOL],
                        tool_choice={'type': 'tool', 'name': 'set_trip'},
                        system=f'{RULES} Today is {today:%A %d %B %Y}. Turn the traveller\'s words into planner '
                               f'settings with the set_trip tool. If they give no dates, start two weeks from today. '
                               f'If they give no group, assume 2 adults. Record every assumption.')
    call = next((b for b in resp.get('content', []) if b.get('type') == 'tool_use'), None)
    if not call:
        raise HTTPException(502, 'We could not read that trip. Try naming the place and how many days.')
    a = call['input']
    dest = _find(a.get('destination'))
    if not dest:
        raise HTTPException(400, f"We could not find \"{a.get('destination')}\". Try a town, district or PIN code.")
    origin = _find(a.get('origin')) if a.get('origin') else None
    try:
        start = dt.date.fromisoformat(a['start']) if a.get('start') else today + dt.timedelta(days=14)
    except ValueError:
        start = today + dt.timedelta(days=14)
    start = max(start, today)
    try:
        req = planner.PlanIn(destination=dest[0], origin=origin[0] if origin else None, start=start,
                             days=a.get('days', 4), adults=a.get('adults', 2), children=a.get('children', 0),
                             seniors=a.get('seniors', 0), mode=a.get('mode', 'road'),
                             interests=[i for i in a.get('interests', []) if i in INTERESTS] or ['nature', 'heritage'],
                             pace=a.get('pace', 'balanced'), max_altitude_m=a.get('max_altitude_m'))
        plan = await planner.make_plan(req)
    except ValueError as e:
        raise HTTPException(400, str(e))
    summary = await claude(
        [{'role': 'user', 'content': f'The traveller wrote: {body.text}\n\nThe planner made this plan '
                                     f'(JSON):\n{json.dumps(plan_digest(plan), ensure_ascii=False, default=str)}\n\n'
                                     'In at most 110 words, tell them what to expect and what matters most for '
                                     'their group, using only this plan.'}],
        system=RULES, max_tokens=400)
    return {'plan': plan, 'request': json.loads(req.model_dump_json()),
            'understood': {'destination': f"{plan['destination']['name']}, {plan['destination']['district']}",
                           'origin': f"{plan['origin']['name']}, {plan['origin']['district']}" if plan.get('origin') else None,
                           'assumed': a.get('assumed', [])[:6]},
            'summary': _text(summary), 'model': settings.ai_model}


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=600)
    plan: dict
    history: list[dict] = Field(default_factory=list, max_length=8)


async def _run_tool(name: str, args: dict) -> object:
    lat, lon = float(args.get('lat', 0)), float(args.get('lon', 0))
    if not (6 <= lat <= 38 and 66 <= lon <= 100):
        return {'error': 'That point is outside India.'}
    if name == 'help_nearby':
        return [{k: h[k] for k in ('name', 'kind', 'distance_km', 'district')} for h in geo.help_mix(lat, lon)]
    if name == 'places_nearby':
        rows = geo.places_near(lat, lon, radius_km=60, limit=10, kinds=[args['kind']] if args.get('kind') else None)
        return [{k: p.get(k) for k in ('name', 'kind', 'description', 'distance_km')} for p in rows]
    if name == 'warnings_at':
        if not live.STORE.updated:
            await live.STORE.refresh()
        return [{k: v for k, v in a.public().items() if k in ('event', 'headline', 'severity', 'sender', 'expires')}
                for a in live.STORE.at(lat, lon)[:6]]
    return {'error': 'unknown tool'}


@router.post('/ask')
async def ask(body: AskIn, request: Request):
    if not enabled():
        raise HTTPException(503, 'The AI assistant is switched off on this server.')
    _limit(request)
    digest = plan_digest(body.plan)
    messages: list[dict] = []
    for turn in body.history[-6:]:
        if turn.get('role') in ('user', 'assistant') and isinstance(turn.get('content'), str):
            messages.append({'role': turn['role'], 'content': turn['content'][:1500]})
    messages.append({'role': 'user', 'content': body.question})
    system = (f'{RULES} Today is {dt.date.today():%d %B %Y}. The traveller\'s trip plan (JSON):\n'
              f'{json.dumps(digest, ensure_ascii=False, default=str)}\nUse the tools for anything not in the plan. '
              f'Keep answers under 120 words.')
    used: list[str] = []
    for _ in range(4):
        resp = await claude(messages, system=system, tools=ASK_TOOLS, max_tokens=700)
        calls = [b for b in resp.get('content', []) if b.get('type') == 'tool_use']
        if resp.get('stop_reason') != 'tool_use' or not calls:
            return {'answer': _text(resp), 'used': used, 'model': settings.ai_model}
        messages.append({'role': 'assistant', 'content': resp['content']})
        results = []
        for c in calls:
            used.append(c['name'])
            out = await _run_tool(c['name'], c.get('input') or {})
            results.append({'type': 'tool_result', 'tool_use_id': c['id'], 'content': json.dumps(out, ensure_ascii=False, default=str)})
        messages.append({'role': 'user', 'content': results})
    return {'answer': 'I could not finish looking that up. Try asking in a simpler way.', 'used': used,
            'model': settings.ai_model}
