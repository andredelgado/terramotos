"""Location reports use the same seats, rounded epicentres and distances as Near a place."""
import json
import math
from html import escape

from site_archive import (HISTORY, PLACES, REGIONS, TODAY, LANGS, activity_summary, event_label,
                          event_path, home_path, method_path, number, write_page)

# A short selection with distinct histories, rather than a page for every seat.
TOWNS = ("porto", "coimbra", "lisboa", "setubal", "evora", "sines", "lagos", "faro",
         "ponta-delgada", "angra-do-heroismo", "horta", "funchal")
RADIUS = 50
DAY = 86400


def place_path(lang, slug):
    if lang == "en" and slug == "lisboa":
        slug = "lisbon"
    return PLACES[lang][0] + slug + "/"


def distance(event, seat):
    lat, lon = seat[2:4]
    dy, dx = math.radians(event["lat"] - lat), math.radians(event["lon"] - lon)
    h = (math.sin(dy / 2) ** 2 + math.cos(math.radians(lat)) *
         math.cos(math.radians(event["lat"])) * math.sin(dx / 2) ** 2)
    return 12742 * math.asin(min(1, math.sqrt(h)))


def nearby(events, seats):
    """Newest first. One epicentre is counted once even in overlapping circles."""
    south, north = min(s[2] for s in seats) - 0.46, max(s[2] for s in seats) + 0.46
    west, east = min(s[3] for s in seats) - 0.65, max(s[3] for s in seats) + 0.65
    rows = []
    for e in events:
        if south <= e["lat"] <= north and west <= e["lon"] <= east:
            km, seat = min((distance(e, s), s) for s in seats)
            if km <= RADIUS:
                rows.append(dict(e, km=km, town=seat[1]))
    return rows


def local_map(lang, seats, land, year):
    """North-up local equirectangular view. The cut is great-circle, independent of projection."""
    lat = (min(s[2] for s in seats) + max(s[2] for s in seats)) / 2
    lon = (min(s[3] for s in seats) + max(s[3] for s in seats)) / 2
    dx = 111.195 * math.cos(math.radians(lat))
    scale = min(148 / (RADIUS + max(abs(s[2] - lat) * 111.195 for s in seats)),
                300 / (RADIUS + max(abs(s[3] - lon) * dx for s in seats)))

    def point(x, y):
        return 320 + (x - lon) * dx * scale, 168 - (y - lat) * 111.195 * scale

    pt = lang == "pt"
    if pt:
        legend = "Os quadrados assinalam as sedes de concelho." if len(seats) > 1 else "O círculo marca o raio de 50 km."
        caption = ("1 epicentro" if len(year) == 1 else f"{len(year)} epicentros") + " nos últimos 365 dias. " + legend
    else:
        legend = "Squares mark municipal seats." if len(seats) > 1 else "The circle marks the 50 km radius."
        caption = ("1 epicentre" if len(year) == 1 else f"{len(year)} epicentres") + " in the last 365 days. " + legend
    parts = ['<figure class="local"><svg viewBox="0 0 640 336" role="img" aria-labelledby="map-caption">',
             '<g class="land">']
    for _, coords in land:
        points = [point(x, y) for x, y in zip(coords[::2], coords[1::2])]
        xs, ys = zip(*points)
        if max(xs) < 0 or min(xs) > 640 or max(ys) < 0 or min(ys) > 336:
            continue
        parts.append('<polygon points="' + ' '.join(f'{x:.1f},{y:.1f}' for x, y in points) + '"/>')
    parts.append('</g>')
    if len(seats) == 1:
        parts.append(f'<circle cx="320" cy="168" r="{RADIUS * scale:.1f}" fill="none" stroke="currentColor" '
                     'stroke-dasharray="4 5" opacity=".55"/>')
    parts.append('<g class="dot" fill-opacity=".72">')
    for e in year:
        x, y = point(e["lon"], e["lat"])
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.3"/>')
    parts.append('</g><g fill="currentColor" font-size="21">')
    for slug, name, y, x, _ in seats:
        x, y = point(x, y)
        parts.append(f'<rect x="{x-5:.1f}" y="{y-5:.1f}" width="10" height="10" stroke="var(--bg)" stroke-width="2"/>')
        if len(seats) == 1 or slug in ("lagos", "faro", "alcoutim"):
            parts.append(f'<text x="{x:.1f}" y="{y-11:.1f}" text-anchor="middle" stroke="var(--bg)" '
                         f'stroke-width="5" paint-order="stroke">{escape(name)}</text>')
    parts.append(f'<path d="M22 310v6h{25 * scale:.1f}v-6 M604 46V18l-7 12m7-12 7 12" '
                 'stroke="currentColor" fill="none" stroke-width="2"/><text x="22" y="302">25 km</text>'
                 '<text x="604" y="69" text-anchor="middle">N</text></g></svg>'
                 f'<figcaption id="map-caption" class="meta">{caption}</figcaption></figure>')
    return "".join(parts)


def reference(lang, name):
    if lang == "en":
        return "from " + ("Lisbon" if name == "Lisboa" else name)
    return {"Porto": "do", "Funchal": "do", "Horta": "da"}.get(name, "de") + " " + name


def place_rows(lang, events):
    rows = []
    for e in events:
        km = f'{e["km"]:.1f}'.replace(".", "," if lang == "pt" else ".")
        distance_label = f'{km} km {escape(reference(lang, e["town"]))}'
        rows.append(f'<li><a href="{event_path(lang, e["id"])}">{event_label(lang, e)}'
                    f'<span>{distance_label}</span></a></li>')
    return '<ul class="events">' + "".join(rows) + '</ul>'


def write_places(source, destination, events, snapshot, origin):
    places = json.loads((source / "places.json").read_text(encoding="utf-8"))
    land = json.loads((source / "map.json").read_text(encoding="utf-8"))["land"]
    by_slug = {s[0]: s for s in places}
    areas = {slug: [by_slug[slug]] for slug in TOWNS}
    areas["algarve"] = [s for s in places if s[4] == "Faro"]
    end = snapshot.timestamp()
    current = [e for e in reversed(events) if e["t"] <= end]
    groups = {slug: nearby(current, seats) for slug, seats in areas.items()}
    paths = []
    for lang in LANGS:
        pt = lang == "pt"
        other = "en" if pt else "pt"
        names = {slug: seats[0][1] for slug, seats in areas.items()}
        names["algarve"] = "Algarve"
        if not pt:
            names["lisboa"] = "Lisbon"
        directory = ""
        for region, (label, _, url) in enumerate(REGIONS[lang]):
            directory += f'<h2><a href="{url}">{label}</a></h2><ul class="years">'
            for slug, seats in areas.items():
                if {"Açores": 1, "Madeira": 2}.get(seats[0][4], 0) != region:
                    continue
                count = sum(e["t"] > end - 30 * DAY for e in groups[slug])
                directory += f'<li><a href="{place_path(lang, slug)}"><span>{escape(names[slug])}</span><b>{count}</b></a></li>'
            directory += '</ul>'
        title = "Sismos por localidade em Portugal" if pt else "Earthquakes by location in Portugal"
        desc = ("Sismos nos últimos 30 dias num raio de 50 km de cada sede de concelho. No Algarve, juntamos os 16 círculos. As áreas sobrepõem-se." if pt else
                "Earthquakes over the last 30 days within 50 km of each municipal seat. The Algarve report combines all 16 circles. Areas overlap.")
        kicker = f'{snapshot:%Y-%m-%d · %H:%M} UTC'
        credit = ('<p class="meta">' + ("Coordenadas das sedes de concelho" if pt else "Municipal seat coordinates")
                  + ' · <a href="https://www.geonames.org/">GeoNames</a> '
                  '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · Natural Earth</p>')
        nav = (f'<nav><a href="{TODAY[lang][0]}">{TODAY[lang][1]}</a>'
               f'<a href="{HISTORY[lang][0]}">{HISTORY[lang][1]}</a>'
               f'<a href="{method_path(lang)}">{"Metodologia" if pt else "Methodology"}</a></nav>')
        more = ("Para consultar qualquer outro concelho, abra o mapa e escolha «Perto de um lugar»." if pt else
                "For another municipality, open the map and choose “Near a place”.")
        directory += f'<p><a href="{home_path(lang)}#v=map&amp;period=30d">{more}</a></p>'
        write_page(destination, origin, lang, PLACES[lang][0], PLACES[other][0], title, desc,
                   directory + credit + nav, kicker=kicker)
        paths.append(PLACES[lang][0])

        for slug, seats in areas.items():
            name, group = names[slug], groups[slug]
            year = [e for e in group if e["t"] > end - 365 * DAY]
            month = sum(e["t"] > end - 30 * DAY for e in year)
            if slug == "algarve":
                title = "Sismos no Algarve e ao largo da costa" if pt else "Earthquakes in and around the Algarve"
                desc = ("Contamos uma vez cada epicentro até 50 km de pelo menos uma das 16 sedes de concelho do Algarve. A área inclui o mar e parte das regiões vizinhas." if pt else
                        "We count each epicentre within 50 km of any of the Algarve’s 16 municipal seats once. This includes offshore areas and parts of neighbouring regions.")
                links = "".join(f'<a href="{place_path(lang, town)}">{escape(names[town])}</a>' for town in ["lagos", "faro"])
            else:
                prep = {"porto": "no", "funchal": "no", "horta": "na"}.get(slug, "em")
                title = f"Sismos {prep} {name} e arredores" if pt else f"Earthquakes near {name}"
                desc = (f"Epicentros num raio de 50 km {reference(lang, name)}. A distância é medida à superfície a partir da sede do concelho." if pt else
                        f"Epicentres within 50 km of {name}. We measure distance along the surface from the municipal seat.")
                links = (f'<a href="{home_path(lang)}#v=map&amp;period=1y&amp;near={slug}&amp;km=50">'
                         + ("Abrir mapa interativo" if pt else "Open interactive map") + '</a>')
                if seats[0][4] == "Faro":
                    links += f'<a href="{place_path(lang, "algarve")}">Algarve</a>'
            summary, window = activity_summary(lang, group, snapshot)
            if not window and group:
                last = group[0]
                intro = "Sem registos nas últimas 24 horas. Último sismo" if pt else "No records in the last 24 hours. Latest earthquake"
                summary = f'<p>{intro} · <a href="{event_path(lang, last["id"])}">{event_label(lang, last, inline=True)}</a></p>'
            counts = ((month, "30 dias" if pt else "30 days"), (len(year), "365 dias" if pt else "365 days"),
                      (len(group), "Arquivo completo" if pt else "Full archive"))
            body = summary + '<dl class="counts">' + "".join(
                f'<div><dt>{period}</dt><dd>{number(lang, n)}</dd></div>' for n, period in counts) + '</dl>'
            body += local_map(lang, seats, land, year) + f'<nav>{links}</nav>'
            body += ('<p class="meta">' + ("Um sismo mais distante também pode ser sentido aqui. As coordenadas dos epicentros estão arredondadas a 0,01°." if pt else
                     "More distant earthquakes may also be felt here. Epicentre coordinates are rounded to 0.01°.") + '</p>')
            if group:
                body += '<h2>' + ("Sismos mais recentes" if pt else "Latest earthquakes") + '</h2>' + place_rows(lang, group[:10])
                strongest = sorted((e for e in group if e["m"] is not None), key=lambda e: -e["m"])[:3]
                if strongest:
                    body += ('<h2>' + ("Maiores magnitudes do arquivo local" if pt else "Largest magnitudes in the local archive")
                             + '</h2><p class="meta">' + ("As escalas variam. Os registos mais antigos podem estar incompletos." if pt else
                             "Scales vary. Older records may be incomplete.") + '</p>' + place_rows(lang, strongest))
            back = f'<a href="{PLACES[lang][0]}">{PLACES[lang][1]}</a>'
            path = place_path(lang, slug)
            write_page(destination, origin, lang, path, place_path(other, slug), title, desc, body + credit + nav,
                       kicker=back + ' · ' + kicker)
            paths.append(path)
    return paths
