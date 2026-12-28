"""Bilingual guides and reproducible comparisons, built from the published catalogue."""
import datetime as dt
from html import escape
from pathlib import Path

import build_content
from site_archive import (ACTIVITY, HISTORY, LANGS, LARGEST, LISBON, PLACES, REGIONS, SCALES, TODAY,
                          archive_path, event_label, event_path, home_path, method_path, number, stamp, write_page)
from site_places import place_path, write_places

GUIDES = Path(__file__).resolve().parents[1] / "content/guides"


def guide(name, lang):
    path = GUIDES / f"{name}.{lang}.md"
    fields, text = build_content.parse(path.read_text(encoding="utf-8"), str(path))
    # Standalone articles start at h1. The app embeds the same Markdown format below h2.
    return fields["title"], fields["summary"], build_content.render(text, heading="h2")


def links(lang, *sections):
    return '<nav>' + "".join(f'<a href="{section[lang][0]}">{section[lang][1]}</a>'
                             for section in sections) + '</nav>'


def article_links(lang, stories, ids=None):
    rows = []
    for story in stories:
        if ids and story["id"] not in ids:
            continue
        entry = story.get(lang) or story.get("en") or story["pt"]
        rows.append(f'<li><a href="{event_path(lang, story["id"])}"><b>{escape(entry["title"])}</b>'
                    f'<span>{escape(entry["summary"])}</span></a></li>')
    return "".join(rows)


def frequency(lang, events, snapshot):
    pt = lang == "pt"
    end = snapshot.replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - dt.timedelta(days=365)
    earlier = start - dt.timedelta(days=365)
    previous = [0] * 3
    recent = [0] * 3
    threshold = [0] * 3
    a, b, c = earlier.timestamp(), start.timestamp(), end.timestamp()
    for e in events:
        if a <= e["t"] < b:
            previous[e["r"]] += 1
        if b <= e["t"] < c:
            recent[e["r"]] += 1
            if e["m"] is not None and e["m"] >= 3:
                threshold[e["r"]] += 1
    total = number(lang, sum(recent))
    daily = f'{sum(recent) / 365:.1f}'.replace(".", "," if pt else ".")
    last = (end - dt.timedelta(days=1)).date()
    before = (start - dt.timedelta(days=1)).date()
    caption = (f"Entre {start.date()} e {last}, o catálogo registou {total} sismos, uma média de {daily} por dia."
               if pt else f"From {start.date()} to {last}, the catalogue recorded {total} earthquakes, an average of {daily} per day.")
    prev = (f"O período anterior vai de {earlier.date()} a {before}. A coluna M ≥ 3 usa a magnitude apresentada em cada ficha no período recente, em escalas diferentes." if pt else
            f"The previous period ran from {earlier.date()} to {before}. M ≥ 3 uses the magnitude displayed for each recent event, across different scales.")
    columns = ["Região", "Anterior", "Recente", "M ≥ 3"] if pt else ["Region", "Previous", "Latest", "M ≥ 3"]
    head = "".join(f'<th scope="col">{col}</th>' for col in columns)
    rows = ""
    for r, (name, _, path) in enumerate(REGIONS[lang]):
        rows += (f'<tr><th scope="row"><a href="{path}">{name}</a></th>'
                 + "".join(f'<td>{number(lang, group[r])}</td>' for group in (previous, recent, threshold)) + '</tr>')
    return (f'<table><caption>{caption}</caption><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>'
            f'<p class="meta">{prev}</p>')


def ranking(lang, events):
    pt = lang == "pt"
    measured = sorted((e for e in events if e["mw"] is not None), key=lambda e: (-e["mw"], e["t"], e["id"]))
    count, total = number(lang, len(measured)), number(lang, len(events))
    explanation = (f"Há {count} registos com magnitude de momento entre os {total} sismos do catálogo. "
                   "Ordenamos esses registos pelo campo mw do ficheiro CSV, incluindo variantes como Mwp. "
                   "Em caso de empate, aparece primeiro o mais antigo. A ficha individual pode destacar outra escala." if pt else
                   f"Of {total} earthquakes in the catalogue, {count} have a moment magnitude. "
                   "We rank these by the mw field in the CSV, including variants such as Mwp. "
                   "Ties show the earlier earthquake first. An event page may feature a different scale.")
    heading = "Como se fez a comparação?" if pt else "How were the events compared?"
    listing = ""
    for e in measured[:10]:
        value = f'{e["mw"]:.2f}'.replace(".", "," if pt else ".")
        label = event_label(lang, e, measure="Mw " + value)
        listing += f'<li><a href="{event_path(lang, e["id"])}">{label}</a></li>'
    return (f'<ol class="events ranked">{listing}</ol><h2>{heading}</h2><p>{explanation}</p>'
            f'<p><a href="{method_path(lang)}">' + ("Consultar os dados e a metodologia" if pt else
                                                     "Inspect the data and methodology") + '</a></p>')


def write_reports(source, destination, events, stories, snapshot, origin):
    paths = write_places(source, destination, events, snapshot, origin)
    first = stamp(events[0]).year
    for lang in LANGS:
        pt = lang == "pt"
        other = "en" if pt else "pt"

        def page(section, title, description, body, kicker=""):
            path = section[lang][0]
            write_page(destination, origin, lang, path, section[other][0], title, description, body, kicker=kicker)
            paths.append(path)

        title, desc, text = guide("1755", lang)
        history_link = f'<a href="{HISTORY[lang][0]}">{HISTORY[lang][1]}</a>'
        page(LISBON, title, desc, text + '<ul class="events">' + article_links(lang, stories, {"19690228-c63c"})
             + '</ul>' + links(lang, SCALES, LARGEST), history_link)

        desc = ("Do tsunami de 1755 ao sismo de Sines em 2024, conheça os relatos, os registos instrumentais e os efeitos em terra." if pt else
                "From the 1755 tsunami to the 2024 Sines earthquake, explore eyewitness accounts, instrumental records and the effects on land.")
        intro = ("Relato histórico anterior ao início do catálogo" if pt else "A historical account from before the catalogue began")
        body = (f'<ul class="events"><li><a href="{LISBON[lang][0]}"><b>{LISBON[lang][1]}</b><span>{intro}</span></a></li>'
                + article_links(lang, stories) + '</ul>' + links(lang, LARGEST, SCALES, ACTIVITY)
                + f'<p><a href="{archive_path(lang)}">' + ("Arquivo por ano" if pt else "Browse by year") + '</a></p>')
        page(HISTORY, "Terramotos históricos em Portugal" if pt else "Historic earthquakes in Portugal", desc, body)

        title, desc, text = guide("scales", lang)
        page(SCALES, title, desc, text + '<ul class="events">' + article_links(lang, stories, {"20240826-32b1", "19690228-c63c"})
             + '</ul>' + links(lang, LARGEST, ACTIVITY, TODAY))

        title, desc, text = guide("activity", lang)
        locations = "".join(f'<a href="{place_path(lang, slug)}">{name}</a>' for slug, name in
                            [("evora", "Évora"), ("horta", "Horta"), ("ponta-delgada", "Ponta Delgada"), ("funchal", "Funchal")])
        stats = ("Explorar estatísticas" if pt else "Explore statistics")
        method = ("Metodologia" if pt else "Methodology")
        body = (frequency(lang, events, snapshot) + f'<nav><a href="{home_path(lang)}#v=stats">{stats}</a>'
                f'<a href="{method_path(lang)}">{method}</a></nav>' + text + f'<nav>{locations}</nav>'
                + links(lang, PLACES, SCALES, TODAY))
        page(ACTIVITY, title, desc, body)

        desc = (f"Os dez maiores valores de magnitude de momento (Mw) no catálogo desde {first}, incluindo o mar em redor do continente, dos Açores e da Madeira." if pt else
                f"The ten largest moment magnitudes (Mw) in the catalogue since {first}, including the waters around mainland Portugal, the Azores and Madeira.")
        note = ("Faltam medições para muitos sismos antigos. O terramoto de Lisboa de 1755 antecede o catálogo e tem estimativas históricas próprias." if pt else
                "Many early earthquakes have no measurements. The 1755 Lisbon earthquake predates the catalogue and has its own historical estimates.")
        page(LARGEST, LARGEST[lang][1] + (f" desde {first}" if pt else f" since {first}"), desc,
             ranking(lang, events) + f'<p>{note}</p>' + links(lang, LISBON, HISTORY, SCALES, ACTIVITY))
    return paths
