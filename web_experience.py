"""Static, localized entry points for browsing and studying the app's model catalog."""
import html
import hashlib
import json
import os
from functools import cache
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parent
SITE = "https://ar-asia.luopeike.com"
APP_STORE = "https://apps.apple.com/app/id6766551832"


@cache
def asset_digest(path):
    return hashlib.sha256((ROOT / path.lstrip("/")).read_bytes()).hexdigest()[:12]


def asset_url(path):
    return path + "?v=" + asset_digest(path)


def esc(value):
    return html.escape(str(value or ""), quote=True)


def json_script(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def stem(model):
    return Path(model["filename"]).stem


def slug(model):
    return stem(model).replace("_", "-")


class Experience:
    def __init__(self, models, locales, language_names):
        self.models = models
        self.locales = locales
        self.language_names = language_names
        self.copy = json.loads((ROOT / "data/web-copy.json").read_text())
        self.help_copy = json.loads((ROOT / "data/help-copy.json").read_text())
        route = json.loads((ROOT / "data/crab-route.json").read_text())
        self.route_copy = route["locales"]
        by_id = {model["id"]: model for model in models}
        self.route_models = [by_id[uid] for uid in route["models"]]
        self.config = json.loads((ROOT / "data/experience.json").read_text())
        self.assets = json.loads((ROOT / "data/web-assets.json").read_text())["models"]
        self.showcase = json.loads((ROOT / "data/home-showcase.json").read_text())
        expected = set(self.copy["en-US"])
        for locale in locales:
            if set(self.copy[locale]) != expected:
                raise ValueError("Incomplete website translations: " + locale)
            if locale not in self.showcase["locales"]:
                raise ValueError("Incomplete home showcase translations: " + locale)
        known = {stem(model) for model in models}
        for key in self.config["featured"]:
            if key not in known:
                raise ValueError("Unknown featured model: " + key)
        for item in self.showcase["heroSpecimens"]:
            if item["stem"] not in known:
                raise ValueError("Unknown hero showcase model: " + item["stem"])
        for theme in self.config["themes"].values():
            if not set(theme["models"]).issubset(known):
                raise ValueError("Unknown theme model")

    def model_by_stem(self, key):
        return next(model for model in self.models if stem(model) == key)

    def name(self, model, locale):
        return model.get(self.locales[locale]["name_key"]) or model["name_en"]

    def app_url(self, locale, surface):
        provider = os.environ.get("APP_STORE_PROVIDER_TOKEN", "")
        parameters = {"ct": "website_" + locale + "_" + surface, "mt": "8"}
        if provider:
            parameters["pt"] = provider
        return APP_STORE + "?" + urlencode(parameters)

    def model_data(self, model, locale):
        names = [model.get(spec["name_key"], "") for spec in self.locales.values()]
        asset = self.assets.get(model["id"], {})
        thumbnail = "/model-images/" + stem(model) + "_thumb.jpeg"
        fallback_base = self.config.get("imageFallbackBaseURL", "").rstrip("/")
        thumbnail_fallback = fallback_base + "/thumbnails/" + stem(model) + "_thumb-" + asset_digest(thumbnail) + ".jpeg" if fallback_base else ""
        return {
            "id": model["id"], "slug": slug(model), "name": self.name(model, locale),
            "names": names, "scientific": model.get("scientific_name", ""),
            "category": model["category"],
            "categoryLabel": self.locales[locale]["category_labels"][model["category"]],
            "animated": bool(model.get("has_animation")),
            "featured": stem(model) in self.config["featured"],
            "themes": [key for key, theme in self.config["themes"].items() if stem(model) in theme["models"]],
            "image": "/model-images/" + stem(model) + "_preview.jpeg",
            "thumbnail": asset_url(thumbnail), "thumbnailFallback": thumbnail_fallback,
            "url": "/" + locale + "/models/" + slug(model) + "/",
            "glb": asset.get("glb_url", ""),
            "usdz": model["download_url"],
            "creator": asset.get("creator", "ffish.asia / floraZia.com"),
            "source": model["sketchfab_url"],
        }

    def runtime(self, models, locale, surface, **extra):
        payload = {"locale": locale, "surface": surface, "copy": self.copy[locale],
                   "models": [self.model_data(model, locale) for model in models], **extra}
        return (
            '<script id="experience-data" type="application/json">' + json_script(payload) + "</script>\n"
            '<script defer src="' + asset_url("/assets/vendor/icons.js") + '"></script>\n'
            '<script type="module" src="' + asset_url("/assets/experience.js") + '"></script>'
        )

    def header(self, locale, path=""):
        text, spec = self.copy[locale], self.locales[locale]
        model_current = ' aria-current="page"' if path == "models/" else (
            ' aria-current="location"' if path.startswith("models/") else "")
        study_current = ' aria-current="page"' if path == "study-cards/" else ""
        help_current = ' aria-current="page"' if path == "help" else ""
        surface = "home" if not path else ("study" if path == "study-cards/" else (
            "theme" if path.startswith("collections/") else ("model" if path.startswith("models/") and path.count("/") > 1 else "catalog")))
        tracking_class = "" if path in ("help", "privacy-policy") else " app-store-link"
        options = "".join(
            '<option value="/' + candidate + "/" + path + '"' + (" selected" if candidate == locale else "") + ">" + esc(label) + "</option>"
            for candidate, label in self.language_names.items()
        )
        language_links = "".join(
            f'<a href="/{candidate}/{path}" lang="{self.locales[candidate]["lang"]}" hreflang="{candidate}">{esc(label)}</a>'
            for candidate, label in self.language_names.items()
        )
        return f"""
    <header class="site-header">
      <a class="brand" href="/{locale}/"><img src="{asset_url('/apple-touch-icon.png')}" alt="" width="36" height="36"><span>Little Nature</span></a>
      <div class="header-actions">
        <nav class="nav-links" aria-label="{esc(spec['models'])}">
          <a href="/{locale}/models/"{model_current}>{esc(spec['models'])}</a>
          <a class="study-link" href="/{locale}/study-cards/"{study_current}><i data-lucide="book-open"></i>{esc(text['studyCards'])}<span class="selection-badge" data-selection-count hidden>0</span></a>
          <a href="/{locale}/help"{help_current}>{esc(spec['help'])}</a>
        </nav>
        <select class="language-select" aria-label="{esc(spec['language_label'])}" onchange="if(this.value)location.href=this.value">{options}</select>
        <a class="button secondary store-nav{tracking_class}" data-surface="{surface}" href="{esc(self.app_url(locale, surface))}">{esc(spec['app_store'])}<i data-lucide="arrow-up-right"></i></a>
      </div>
      <noscript><nav class="language-noscript" aria-label="{esc(spec['language_label'])}">{language_links}</nav></noscript>
    </header>"""

    def footer(self, locale):
        spec = self.locales[locale]
        return f"""
    <footer class="experience-footer">
      <span>Little Nature · <a href="https://creativecommons.org/publicdomain/zero/1.0/">CC0</a></span>
      <a href="https://sketchfab.com/ffishAsia-and-floraZia">ffish.asia / floraZia.com · Sketchfab</a>
      <a href="/{locale}/privacy-policy">{esc(spec['privacy'])}</a>
    </footer>"""

    def app_band(self, locale, surface):
        text = self.copy[locale]
        body = self.route_copy[locale]["appIntro"] if surface == "home" else text["appBody"]
        eyebrow = f'<p class="section-eyebrow">{esc(self.showcase["locales"][locale]["appEyebrow"])}</p>' if surface == "home" else ""
        return f"""
    <aside class="app-band" data-reveal>
      <div class="app-band-inner">
        <img src="{asset_url('/app-icon.png')}" alt="" width="64" height="64" loading="lazy">
        <div class="app-band-copy">{eyebrow}<h2>{esc(text['appTitle'])}</h2><p>{esc(body)}</p><p class="spatial-status">{esc(text['visionStatus'])}</p></div>
        <a class="button app-store-link" data-surface="{esc(surface)}" href="{esc(self.app_url(locale, surface))}">{esc(text['appCta'])}<i data-lucide="arrow-up-right"></i></a>
      </div>
    </aside>"""

    def head(self, locale, path, title, description, schema):
        language = self.locales[locale]["lang"]
        route_style = f'<link rel="stylesheet" href="{asset_url("/style/observation.css")}">' if not path else ""
        body_class = "experience-site home-page" if not path else "experience-site"
        alternates = "".join(
            f'<link rel="alternate" hreflang="{candidate}" href="{SITE}/{candidate}/{path}">\n'
            for candidate in self.locales
        )
        return f"""<!DOCTYPE html>
<html lang="{esc(language)}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <meta name="robots" content="index, follow">
  <meta name="apple-itunes-app" content="app-id=6766551832">
  <link rel="canonical" href="{SITE}/{locale}/{path}">
  {alternates}<link rel="alternate" hreflang="x-default" href="{SITE}/en-US/{path}">
  <link rel="icon" href="{asset_url('/favicon.ico')}" sizes="any">
  <link rel="icon" type="image/png" sizes="32x32" href="{asset_url('/favicon-32.png')}">
  <link rel="icon" type="image/png" sizes="64x64" href="{asset_url('/favicon-64.png')}">
  <link rel="apple-touch-icon" sizes="180x180" href="{asset_url('/apple-touch-icon.png')}">
  <link rel="stylesheet" href="{asset_url('/style/base.css')}">
  <link rel="stylesheet" href="{asset_url('/style/experience.css')}">{route_style}
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{SITE}/{locale}/{path}">
  <meta property="og:image" content="{SITE}/app-icon.png">
  <meta property="og:image:width" content="1024">
  <meta property="og:image:height" content="1024">
  <meta name="twitter:card" content="summary">
  <meta name="twitter:image" content="{SITE}/app-icon.png">
  <script type="application/ld+json">{json_script(schema)}</script>
</head>
<body class="{body_class}"><div class="scroll-progress" aria-hidden="true"></div><main class="site-shell experience-shell">"""

    def cards(self, models, locale):
        text = self.copy[locale]
        output = []
        for model in models:
            item = self.model_data(model, locale)
            animation = '<span class="animation-mark"><i data-lucide="play"></i>' + esc(self.locales[locale]["animation"]) + "</span>" if item["animated"] else ""
            alt = text["imageAlt"].replace("{name}", item["name"])
            scientific = f'<span class="specimen-scientific">{esc(item["scientific"])}</span>' if item["scientific"] else ""
            output.append(f"""
      <article class="specimen-tile" data-model-id="{item['id']}">
        <a class="specimen-link" href="{item['url']}">
          <div class="specimen-photo"><img src="{item['thumbnail']}" data-fallback-src="{esc(item['thumbnailFallback'])}" alt="{esc(alt)}" width="256" height="144" loading="eager" decoding="async">{animation}</div>
          <div class="specimen-caption"><h3>{esc(item['name'])}</h3>{scientific}<span class="specimen-kind">{esc(item['categoryLabel'])}</span></div>
        </a>
        <button class="icon-button card-toggle" data-card-id="{item['id']}" type="button" aria-pressed="false" title="{esc(text['addCard'])}" aria-label="{esc(text['addCard'] + ': ' + item['name'])}"><i data-lucide="plus"></i></button>
      </article>""")
        return "".join(output)

    def toolbar(self, locale, initial_category=""):
        text, spec = self.copy[locale], self.locales[locale]
        options = f'<option value="">{esc(text["allThemes"])}</option>' + "".join(
            f'<option value="{key}">{esc(text["themes"][key]["title"])}</option>' for key in self.config["themes"]
        )
        categories = f'<option value="">{esc(text["all"])}</option>' + "".join(
            f'<option value="{key}"{" selected" if key == initial_category else ""}>{esc(label)}</option>'
            for key, label in spec["category_labels"].items()
        )
        return f"""
    <form class="catalog-toolbar" role="search">
      <label class="search-field"><i data-lucide="search"></i><span class="sr-only">{esc(text['search'])}</span><input id="model-search" type="search" name="q" autocomplete="off" placeholder="{esc(text['searchPlaceholder'])}"></label>
      <label class="filter-field"><span class="sr-only">{esc(spec['category'])}</span><select id="category-filter">{categories}</select></label>
      <label class="filter-field"><span class="sr-only">{esc(text['theme'])}</span><select id="theme-filter">{options}</select></label>
      <label class="animation-filter"><input id="animated-filter" type="checkbox"><span>{esc(text['animatedOnly'])}</span></label>
    </form>"""

    def theme_links(self, locale, home=False):
        text = self.copy[locale]
        route_link = f'<a class="theme-pill theme-pill-route" href="#compare-two-crabs"><i data-lucide="compass"></i><span>{esc(self.route_copy[locale]["title"])}</span></a>' if home else ""
        return '<nav class="theme-links" aria-label="' + esc(text["theme"]) + '">' + route_link + "".join(
            f'<a class="theme-pill" href="/{locale}/collections/{key}/"><i data-lucide="{theme["icon"]}"></i><span>{esc(text["themes"][key]["title"])}</span></a>'
            for key, theme in self.config["themes"].items()
        ) + "</nav>"

    def hero_showcase_payload(self, locale):
        spec = self.locales[locale]
        items = []
        for entry in self.showcase["heroSpecimens"]:
            model = self.model_by_stem(entry["stem"])
            item = self.model_data(model, locale)
            items.append({
                "id": item["id"],
                "name": item["name"],
                "scientific": item["scientific"],
                "categoryLabel": item["categoryLabel"],
                "animated": item["animated"],
                "image": asset_url(item["image"]),
                "thumbnail": item["thumbnail"],
                "url": item["url"],
                "glb": item["glb"],
                "accent": entry["accent"],
                "animationLabel": spec["animation"],
            })
        return items

    def route_showcase_payload(self, locale):
        route = self.route_copy[locale]
        stops = []
        for model, prompt, availability in zip(self.route_models, route["prompts"], route["appAvailability"]):
            item = self.model_data(model, locale)
            stops.append({
                "id": item["id"],
                "name": item["name"],
                "scientific": item["scientific"],
                "image": asset_url(item["image"]),
                "thumbnail": item["thumbnail"],
                "url": item["url"],
                "glb": item["glb"],
                "animated": item["animated"],
                "prompt": prompt,
                "availability": availability,
            })
        return stops

    def home_hero(self, locale):
        text = self.copy[locale]
        show = self.showcase["locales"][locale]
        items = self.hero_showcase_payload(locale)
        first = items[0]
        proof_items = "".join(f'<li><span class="proof-dot" aria-hidden="true"></span>{esc(item)}</li>' for item in show["proof"])
        play_icon = '<i data-lucide="play" class="hero-switch-anim"></i>'
        switcher = "".join(
            f'<button class="hero-switch-pill{" is-active" if index == 0 else ""}" type="button" role="tab" '
            f'aria-label="{esc(entry["name"])}" aria-selected="{"true" if index == 0 else "false"}" '
            f'tabindex="{0 if index == 0 else -1}" data-hero-index="{index}" data-accent="{esc(entry["accent"])}">'
            f'<img src="{esc(entry["thumbnail"])}" alt="" width="40" height="24" loading="eager">'
            f'<span class="hero-switch-name">{esc(entry["name"])}</span>'
            f'{play_icon if entry["animated"] else ""}'
            f'</button>'
            for index, entry in enumerate(items)
        )
        return f"""
    <section class="home-hero" aria-labelledby="home-title" style="--hero-accent: {esc(first['accent'])}">
      <div class="hero-ambient" aria-hidden="true"></div>
      <div class="hero-copy">
        <p class="hero-kicker"><span class="kicker-dot" aria-hidden="true"></span>{esc(text['homeSubtitle'])}</p>
        <h1 id="home-title">{esc(self.route_copy[locale]['brand'])}</h1>
        <p class="hero-description">{esc(text['catalogDescription'])}</p>
        <div class="hero-actions">
          <a class="button" href="/{locale}/models/">{esc(text['all'])}<i data-lucide="arrow-up-right"></i></a>
          <a class="hero-motion-link" href="/{locale}/collections/motion/"><i data-lucide="play"></i>{esc(text['themes']['motion']['title'])}</a>
        </div>
        <ul class="hero-proof">{proof_items}</ul>
      </div>
      <div class="hero-stage">
        <div class="hero-stage-card" id="hero-stage-card">
          <div class="hero-stage-bar">
            <span class="stage-dots" aria-hidden="true"><i></i><i></i><i></i></span>
            <span class="stage-badge"><i data-lucide="sparkles"></i>{esc(show['stage']['badge'])}</span>
            <span class="stage-anim-pill" id="hero-anim-pill"{" hidden" if not first["animated"] else ""}><i data-lucide="play"></i>{esc(first['animationLabel'])}</span>
            <div class="stage-inline-controls" id="hero-inline-controls" hidden>
              <button class="stage-mini-btn" id="hero-play-toggle" type="button" title="{esc(text['play'])}" aria-label="{esc(text['play'])}" aria-pressed="false" hidden><i data-lucide="play"></i></button>
              <button class="stage-mini-btn" id="hero-reset-view" type="button" title="{esc(text['reset'])}" aria-label="{esc(text['reset'])}"><i data-lucide="rotate-ccw"></i></button>
              <button class="stage-mini-btn" id="hero-close-3d" type="button" title="{esc(text['clear'])}" aria-label="{esc(text['clear'])}"><i data-lucide="x"></i></button>
            </div>
          </div>
          <div class="hero-stage-viewport" id="hero-stage-viewport">
            <img class="hero-specimen" id="hero-specimen-img" src="{esc(first['image'])}" alt="{esc(text['imageAlt'].replace('{name}', first['name']))}" width="1024" height="576" fetchpriority="high">
            <div class="hero-3d-mount" id="hero-3d-mount" hidden></div>
            <div class="hero-stage-status" id="hero-stage-status" role="status" hidden></div>
            <button class="hero-launch-btn" id="hero-launch-3d" type="button"><i data-lucide="box"></i><span>{esc(text['view3d'])}</span></button>
            <a class="hero-specimen-caption" id="hero-specimen-caption" href="{esc(first['url'])}"><span id="hero-caption-name">{esc(first['name'])}</span><i data-lucide="arrow-up-right"></i></a>
          </div>
          <div class="hero-switcher" role="tablist" aria-label="{esc(show['stage']['switcherLabel'])}">{switcher}</div>
        </div>
      </div>
    </section>"""

    def workflow_section(self, locale):
        show = self.showcase["locales"][locale]["workflow"]
        crab = self.model_data(self.model_by_stem("japanese_freshwater_crab_lowpoly"), locale)
        paddle = self.model_data(self.model_by_stem("asian_paddle_crab"), locale)
        sakura = self.model_data(self.model_by_stem("sakura_cherry_blossom"), locale)
        lotus = self.model_data(self.model_by_stem("indian_lotus"), locale)
        visuals = [
            f"""<div class="wf-visual wf-visual-3d" aria-hidden="true">
              <div class="wf-orbit-ring"></div>
              <img src="{esc(crab['thumbnail'])}" alt="" width="256" height="144" loading="lazy">
              <span class="wf-chip"><i data-lucide="box"></i>360° · 3D</span>
            </div>""",
            f"""<div class="wf-visual wf-visual-compare" aria-hidden="true">
              <div class="wf-pair">
                <span class="wf-mini-card"><img src="{esc(crab['thumbnail'])}" alt="" width="128" height="72" loading="lazy"><b>01</b></span>
                <span class="wf-mini-card"><img src="{esc(paddle['thumbnail'])}" alt="" width="128" height="72" loading="lazy"><b>02</b></span>
              </div>
              <span class="wf-chip"><i data-lucide="eye"></i>{esc(self.copy[locale]['observe'])}</span>
            </div>""",
            f"""<div class="wf-visual wf-visual-print" aria-hidden="true">
              <div class="wf-sheet wf-sheet-back"><img src="{esc(lotus['thumbnail'])}" alt="" width="128" height="72" loading="lazy"></div>
              <div class="wf-sheet wf-sheet-front"><img src="{esc(sakura['thumbnail'])}" alt="" width="128" height="72" loading="lazy"><span></span><i></i></div>
              <span class="wf-chip"><i data-lucide="printer"></i>A4 / Letter</span>
            </div>""",
        ]
        cards = "".join(
            f"""<article class="workflow-card" data-reveal style="--j:{index}">
              {visuals[index]}
              <h3>{esc(step['title'])}</h3>
              <p>{esc(step['body'])}</p>
            </article>"""
            for index, step in enumerate(show["steps"])
        )
        return f"""
    <section class="workflow-section" aria-labelledby="workflow-title">
      <header class="band-head band-head--center" data-reveal>
        <p class="section-eyebrow">{esc(show['eyebrow'])}</p>
        <h2 id="workflow-title">{esc(show['title'])}</h2>
      </header>
      <div class="workflow-grid">{cards}</div>
    </section>"""

    def beyond_section(self, locale):
        text = self.copy[locale]
        show = self.showcase["locales"][locale]["beyond"]
        sakura = self.model_data(self.model_by_stem("sakura_cherry_blossom"), locale)
        dragonfly = self.model_data(self.model_by_stem("golden_ringed_dragonfly"), locale)
        frog = self.model_data(self.model_by_stem("forest_green_tree_frog"), locale)
        lotus = self.model_data(self.model_by_stem("indian_lotus"), locale)
        chips = "".join(f'<span class="platform-chip">{esc(chip)}</span>' for chip in show["platformChips"])
        return f"""
    <section class="beyond-section" aria-labelledby="beyond-title">
      <header class="band-head band-head--center" data-reveal>
        <p class="section-eyebrow">{esc(show['eyebrow'])}</p>
        <h2 id="beyond-title">{esc(show['title'])}</h2>
      </header>
      <div class="beyond-row" data-reveal>
        <div class="beyond-visual beyond-cards-stage" id="beyond-cards-stage" data-mode="named">
          <div class="fan-deck" aria-hidden="true">
            <figure class="fan-card fan-card-1">
              <img src="{esc(dragonfly['thumbnail'])}" alt="" width="256" height="144" loading="lazy">
              <figcaption><strong>{esc(dragonfly['name'])}</strong><em>{esc(dragonfly['scientific'])}</em></figcaption>
            </figure>
            <figure class="fan-card fan-card-2">
              <img src="{esc(sakura['thumbnail'])}" alt="" width="256" height="144" loading="lazy">
              <figcaption><strong>{esc(sakura['name'])}</strong><em>{esc(sakura['scientific'])}</em></figcaption>
            </figure>
            <figure class="fan-card fan-card-3">
              <img src="{esc(frog['thumbnail'])}" alt="" width="256" height="144" loading="lazy">
              <figcaption><strong>{esc(frog['name'])}</strong><em>{esc(frog['scientific'])}</em></figcaption>
            </figure>
          </div>
          <div class="beyond-mode-toggle" role="group" aria-label="{esc(text['layout'])}">
            <button class="mode-pill is-active" type="button" data-card-mode="named" aria-pressed="true">{esc(text['namedCards'])}</button>
            <button class="mode-pill" type="button" data-card-mode="matching" aria-pressed="false">{esc(text['matchingCards'])}</button>
          </div>
        </div>
        <div class="beyond-copy">
          <p class="section-eyebrow">{esc(show['cardsBadge'])}</p>
          <h3>{esc(show['cardsTitle'])}</h3>
          <p>{esc(text['studyDescription'])}</p>
          <p class="beyond-meta">{esc(show['cardsMeta'])}</p>
          <a class="button secondary" href="/{locale}/study-cards/"><i data-lucide="printer"></i>{esc(show['cardsCta'])}<i data-lucide="arrow-up-right"></i></a>
        </div>
      </div>
      <div class="beyond-row beyond-row--reverse" data-reveal>
        <div class="beyond-visual beyond-spatial-stage" aria-hidden="true">
          <div class="spatial-window spatial-vision">
            <div class="spatial-chrome"><span>visionOS 2.0+</span><i></i></div>
            <img src="{esc(lotus['thumbnail'])}" alt="" width="256" height="144" loading="lazy">
            <div class="spatial-ornament"><span></span><span></span><span></span></div>
          </div>
          <div class="spatial-window spatial-mac">
            <div class="spatial-chrome"><span>macOS</span></div>
            <img src="{esc(frog['thumbnail'])}" alt="" width="256" height="144" loading="lazy">
          </div>
          <div class="spatial-window spatial-ios">
            <div class="spatial-chrome"><span>AR</span></div>
            <img src="{esc(sakura['thumbnail'])}" alt="" width="256" height="144" loading="lazy">
          </div>
        </div>
        <div class="beyond-copy">
          <p class="section-eyebrow">{esc(show['platformsBadge'])}</p>
          <h3>{esc(show['platformsTitle'])}</h3>
          <p>{esc(text['appBody'])}</p>
          <div class="platform-chips">{chips}</div>
          <a class="button app-store-link" data-surface="home" href="{esc(self.app_url(locale, 'home'))}">{esc(text['appCta'])}<i data-lucide="arrow-up-right"></i></a>
        </div>
      </div>
    </section>"""

    def render_listing(self, locale, category=None, theme=None, home=False):
        text, spec = self.copy[locale], self.locales[locale]
        models = self.models
        path = "models/"
        title = text["catalogTitle"]
        description = text["catalogDescription"]
        observation = ""
        if home:
            path = ""
            title = self.route_copy[locale]["brand"]
            description = self.route_copy[locale]["description"]
            models = [model for key in self.config["featured"] for model in self.models if stem(model) == key]
        elif category:
            path += {"animal": "animals", "plant": "plants", "special": "special"}[category] + "/"
            title = spec["category_labels"][category]
            models = [model for model in models if model["category"] == category]
        elif theme:
            path = "collections/" + theme + "/"
            theme_copy = text["themes"][theme]
            title, description = theme_copy["title"], theme_copy["description"]
            models = [model for model in models if stem(model) in self.config["themes"][theme]["models"]]
            observation = self.observation(locale, theme)
        ordered = {key: index for index, key in enumerate(self.config["featured"])}
        models = sorted(models, key=lambda model: ordered.get(stem(model), len(ordered)))
        url = SITE + "/" + locale + "/" + path
        schema = {"@context": "https://schema.org", "@graph": [
            {"@type": "CollectionPage", "name": title, "description": description, "url": url, "inLanguage": spec["lang"],
             "isPartOf": {"@id": SITE + "/#website"},
             "mainEntity": {"@type": "ItemList", "numberOfItems": len(models), "itemListElement": [
                 {"@type": "ListItem", "position": index + 1, "name": self.name(model, locale),
                  "url": SITE + "/" + locale + "/models/" + slug(model) + "/"}
                 for index, model in enumerate(models)]}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Little Nature", "item": SITE + "/" + locale + "/"},
                *([] if home else [{"@type": "ListItem", "position": 2, "name": title, "item": url}])]},
        ]}
        if home:
            schema["@graph"].append({"@type": "WebSite", "@id": SITE + "/#website",
                                     "name": "Little Nature", "url": SITE + "/" + locale + "/", "inLanguage": spec["lang"]})
            route = self.route_copy[locale]
            schema["@graph"][0]["about"] = {"@id": APP_STORE}
            schema["@graph"].append({"@type": "SoftwareApplication", "@id": APP_STORE,
                                     "name": route["brand"], "downloadUrl": APP_STORE,
                                     "applicationCategory": "EducationalApplication",
                                     "operatingSystem": ["iOS", "iPadOS", "macOS", "visionOS"],
                                     "featureList": [route["title"], route["appIntro"], text["visionStatus"]]})
        more = f'<a class="text-link" href="/{locale}/models/">{esc(text["all"])}<i data-lucide="arrow-up-right"></i></a>' if home else ""
        section_title = text["featured"] if home else title
        result_text = text["results"].replace("{count}", str(len(models))).replace("{total}", str(len(models)))
        empty = f"""<div class="empty-state" id="catalog-empty" hidden><h2>{esc(text['noResults'])}</h2><button class="button secondary" id="reset-filters" type="button"><i data-lucide="rotate-ccw"></i>{esc(text['resetFilters'])}</button><a id="search-all-link" href="/{locale}/models/" hidden>{esc(text['searchAll'])}</a></div>"""
        intro = self.home_hero(locale) if home else f'<section class="catalog-intro"><div><h1>{esc(title)}</h1><p>{esc(description)}</p></div></section>'
        if home:
            show_feat = self.showcase["locales"][locale]["featured"]
            featured_head = f'<div class="catalog-head" data-reveal><p class="section-eyebrow">{esc(show_feat["eyebrow"])}</p><div class="section-heading"><h2>{esc(section_title)}</h2>{more}</div><p class="catalog-sub">{esc(show_feat["subtitle"])}</p></div>'
            catalog_block = f"""
    <section class="catalog-section band-tint" aria-label="{esc(section_title)}">
      {featured_head}
      {self.toolbar(locale, category or '')}
      <p class="result-count" id="result-count" role="status" aria-live="polite">{esc(result_text)}</p>
      <div class="specimen-grid">{self.cards(models, locale)}</div>{empty}
    </section>"""
            body_sections = (
                f"{intro}\n    {self.theme_links(locale, home=True)}\n"
                f"    {self.route_section(locale)}\n"
                f"    {self.workflow_section(locale)}\n"
                f"    {catalog_block}\n"
                f"    {self.beyond_section(locale)}\n"
                f"    {self.app_band(locale, 'home')}"
            )
            extra = {
                "initialCategory": "",
                "theme": "",
                "home": True,
                "heroShowcase": self.hero_showcase_payload(locale),
                "routeShowcase": self.route_showcase_payload(locale),
            }
        else:
            body_sections = f"""
    {intro}
    {self.theme_links(locale, home=False)}
    {observation}
    <section class="catalog-section" aria-label="{esc(section_title)}">
      <div class="section-heading"><h2>{esc(section_title)}</h2>{more}</div>
      {self.toolbar(locale, category or '')}
      <p class="result-count" id="result-count" role="status" aria-live="polite">{esc(result_text)}</p>
      <div class="specimen-grid">{self.cards(models, locale)}</div>{empty}
    </section>
    {self.app_band(locale, 'catalog')}"""
            extra = {"initialCategory": category or "", "theme": theme or "", "home": False}
        return self.head(locale, path, title + (" | Little Nature" if not home else " | " + text["catalogTitle"]), description, schema) + self.header(locale, path) + f"""
    {body_sections}
    {self.footer(locale)}
    </main>{self.runtime(models, locale, 'catalog', **extra)}</body></html>
"""

    def route_section(self, locale):
        route = self.route_copy[locale]
        show = self.showcase["locales"][locale]["route"]
        text = self.copy[locale]
        stops_data = self.route_showcase_payload(locale)
        stops = []
        stage_tabs = []
        for index, (model, stop) in enumerate(zip(self.route_models, stops_data)):
            active = " is-active" if index == 0 else ""
            pressed = "true" if index == 0 else "false"
            step_label = show["stopLabel"].replace("{n}", str(index + 1))
            stops.append(
                f'<li class="lab-stop{active}" data-lab-stop="{index}">'
                f'<div class="lab-stop-meta"><span class="lab-stop-badge">{esc(step_label)}</span>'
                f'<button class="lab-focus-btn" type="button" data-lab-select="{index}" aria-pressed="{pressed}">'
                f'<i data-lucide="eye"></i><span>{esc(text["observe"])}</span></button></div>'
                f'<a href="{esc(stop["url"])}"><img src="{esc(stop["thumbnail"])}" '
                f'width="128" height="72" alt="" loading="lazy"><span>{esc(stop["name"])}'
                f'<i lang="la">{esc(model["scientific_name"])}</i></span></a>'
                f'<p>{esc(stop["prompt"])}</p><small>{esc(stop["availability"])}</small></li>'
            )
            stage_tabs.append(
                f'<button class="lab-tab{" is-active" if index == 0 else ""}" type="button" '
                f'data-lab-select="{index}" aria-pressed="{pressed}">'
                f'<span class="lab-tab-num">0{index + 1}</span><span>{esc(stop["name"])}</span></button>'
            )
        first = stops_data[0]
        return f"""
    <section id="compare-two-crabs" class="observation-section observation-lab band-tint">
      <div class="lab-ambient" aria-hidden="true"></div>
      <div class="lab-grid">
        <div class="lab-copy">
          <div class="lab-head" data-reveal>
            <p class="section-eyebrow">{esc(show['eyebrow'])}</p>
            <h2>{esc(route['title'])}</h2>
            <p class="lab-lede">{esc(route['description'])}</p>
          </div>
          <ol class="lab-list">{"".join(stops)}</ol>
          <div class="lab-earned" id="lab-earned" data-reveal>
            <span class="lab-earned-icon" aria-hidden="true"><i data-lucide="compass"></i></span>
            <div>
              <strong id="lab-earned-title">{esc(show['eyebrow'])}</strong>
              <span id="lab-earned-body">{esc(show['compareHint'])}</span>
            </div>
          </div>
        </div>
        <div class="lab-stage-col">
          <div class="lab-stage-card" id="lab-stage-card" role="region" aria-label="{esc(route['title'])}" tabindex="-1" data-reveal>
            <div class="lab-stage-tabs" role="group" aria-label="{esc(route['title'])}">{"".join(stage_tabs)}</div>
            <div class="lab-stage-viewport" id="lab-stage-viewport">
              <img class="lab-stage-img" id="lab-stage-img" src="{esc(first['image'])}" alt="{esc(text['imageAlt'].replace('{name}', first['name']))}" width="1024" height="576" loading="lazy">
              <div class="lab-3d-mount" id="lab-3d-mount" hidden></div>
              <div class="lab-stage-status" id="lab-stage-status" role="status" hidden></div>
              <div class="lab-callout" id="lab-callout"><i data-lucide="eye"></i><span id="lab-callout-text">{esc(first['prompt'])}</span></div>
            </div>
            <div class="lab-stage-footer">
              <button class="button" id="lab-spin-3d" type="button"><i data-lucide="box"></i><span>{esc(show['spinHere'])}</span></button>
              <a class="button secondary" id="lab-open-detail" href="{esc(first['url'])}">{esc(show['openPage'])}<i data-lucide="arrow-up-right"></i></a>
            </div>
          </div>
        </div>
      </div>
    </section>"""

    def route_backlink(self, model, locale):
        if model not in self.route_models:
            return ""
        return f'<p><a href="/{locale}/#compare-two-crabs">{esc(self.route_copy[locale]["title"])}</a></p>'

    def observation(self, locale, theme):
        text = self.copy[locale]
        prompts = "".join("<li>" + esc(prompt) + "</li>" for prompt in text["themes"][theme]["prompts"])
        return f'<section class="observation-section"><h2>{esc(text["observe"])}</h2><ul>{prompts}</ul></section>'

    def viewer(self, model, locale):
        item, text = self.model_data(model, locale), self.copy[locale]
        alt = text["imageAlt"].replace("{name}", item["name"])
        return f"""
        <div class="viewer-column">
          <div class="viewer-toolbar-slot">
          <div class="viewer-controls" id="viewer-controls" hidden>
            <button class="icon-button" id="animation-toggle" type="button" title="{esc(text['play'])}" aria-label="{esc(text['play'])}" aria-pressed="false" hidden><i data-lucide="play"></i></button>
            <button class="icon-button" id="reset-view" type="button" title="{esc(text['reset'])}" aria-label="{esc(text['reset'])}"><i data-lucide="rotate-ccw"></i></button>
            <button class="icon-button" id="fullscreen-view" type="button" title="{esc(text['fullscreen'])}" aria-label="{esc(text['fullscreen'])}"><i data-lucide="maximize"></i></button>
            <span class="viewer-credit">CC0 · {esc(item['creator'])}</span>
          </div>
          </div>
          <div class="specimen-viewer" id="specimen-viewer" data-model-id="{item['id']}">
            <div class="viewer-poster"><img src="{item['image']}" alt="{esc(alt)}" width="1024" height="576" fetchpriority="high"><button id="load-viewer" class="button viewer-launch" type="button"><i data-lucide="box"></i>{esc(text['view3d'])}</button></div>
            <div class="viewer-stage" id="viewer-stage" hidden></div>
            <div class="viewer-status" id="viewer-status" role="status" hidden><span id="viewer-status-text"></span><button id="retry-viewer" class="button secondary" type="button" hidden><i data-lucide="refresh-cw"></i>{esc(text['retry'])}</button></div>
          </div>
          <p class="provider-note"{" hidden" if item["glb"] else ""}>{esc(text['providerNote'])} <a href="{esc(item['source'])}" target="_blank" rel="noopener noreferrer">{esc(text['sourceViewer'])}<i data-lucide="arrow-up-right"></i></a></p>
        </div>"""

    def detail_actions(self, model, locale):
        item, text = self.model_data(model, locale), self.copy[locale]
        glb = f'<a class="button secondary" href="{esc(item["glb"])}" download>{esc(text["downloadGLB"])}</a>' if item["glb"] else ""
        return f"""<div class="detail-actions">
          <button class="button secondary card-toggle" data-card-id="{item['id']}" type="button" aria-pressed="false"><i data-lucide="plus"></i><span data-card-label>{esc(text['addCard'])}</span></button>
          <a class="button secondary quick-look-link" href="{esc(item['usdz'])}" rel="ar" hidden><img src="{item['image']}" alt="" hidden>{esc(text['quickLook'])}</a>{glb}
        </div>"""

    def render_study(self, locale):
        text = self.copy[locale]
        path = "study-cards/"
        title, description = text["studyTitle"], text["studyDescription"]
        schema = {"@context": "https://schema.org", "@type": "WebApplication", "name": title,
                  "url": SITE + "/" + locale + "/" + path, "description": description,
                  "applicationCategory": "EducationalApplication", "operatingSystem": "Web browser",
                  "isAccessibleForFree": True, "inLanguage": self.locales[locale]["lang"]}
        theme_options = "".join(f'<option value="{key}">{esc(value["title"])}</option>' for key, value in text["themes"].items())
        return self.head(locale, path, title + " | Little Nature", description, schema) + self.header(locale, path) + f"""
    <section class="catalog-intro"><div><h1>{esc(title)}</h1><p>{esc(description)}</p></div></section>
    <section class="study-workspace">
      <div class="study-toolbar">
        <label>{esc(text['paper'])}<select id="paper-size"><option value="A4">A4</option><option value="Letter">Letter</option></select></label>
        <label>{esc(text['layout'])}<select id="card-layout"><option value="named">{esc(text['namedCards'])}</option><option value="matching">{esc(text['matchingCards'])}</option></select></label>
        <label class="scientific-toggle"><input type="checkbox" id="scientific-names" checked>{esc(text['scientificNames'])}</label>
        <button class="button" id="print-cards" type="button"><i data-lucide="printer"></i>{esc(text['print'])}</button>
      </div>
      <div class="selection-toolbar"><p id="study-count" role="status"></p><button class="text-button" id="select-featured" type="button">{esc(text['selectFeatured'])}</button><label class="sr-only" for="study-theme">{esc(text['theme'])}</label><select id="study-theme"><option value="">{esc(text['theme'])}</option>{theme_options}</select><button class="text-button" id="clear-cards" type="button"><i data-lucide="x"></i>{esc(text['clear'])}</button></div>
      <div class="study-preview" id="study-preview" aria-label="{esc(text['preview'])}"></div>
      <div class="empty-state" id="study-empty" hidden><h2>{esc(text['emptySelection'])}</h2><a class="button secondary" href="/{locale}/models/">{esc(text['chooseModels'])}</a></div>
    </section>
    <section class="catalog-section"><div class="section-heading"><h2>{esc(text['chooseModels'])}</h2></div>{self.toolbar(locale)}
      <p class="result-count" id="result-count" role="status" aria-live="polite"></p>
      <div class="specimen-grid">{self.cards(self.models, locale)}</div>
      <div class="empty-state" id="catalog-empty" hidden><h2>{esc(text['noResults'])}</h2><button class="button secondary" id="reset-filters" type="button">{esc(text['resetFilters'])}</button></div>
    </section>{self.app_band(locale, 'study')}{self.footer(locale)}
    </main><div id="print-output" class="print-only"></div><style id="print-page-size"></style>
    {self.runtime(self.models, locale, 'study')}</body></html>"""

    def render_privacy(self, locale):
        copy = json.loads((ROOT / "data/privacy-copy.json").read_text())[locale]
        schema = {"@context": "https://schema.org", "@type": "WebPage", "name": copy["title"],
                  "url": f"{SITE}/{locale}/privacy-policy", "inLanguage": self.locales[locale]["lang"],
                  "description": copy["description"]}
        sections = "".join(f'<section class="section"><h2>{esc(title)}</h2><p>{esc(body)}</p></section>' for title, body in copy["sections"])
        sections += '<section id="website-privacy"></section>'
        return self.head(locale, "privacy-policy", copy["title"] + " | Little Nature", copy["description"], schema) + self.header(locale, "privacy-policy") + f'<article class="content-card"><h1>{esc(copy["title"])}</h1><p class="lead">{esc(copy["lead"])}</p>{sections}<p>{esc(copy["contact"])} cameoshell09@gmail.com</p></article>{self.footer(locale)}</main></body></html>'

    def render_help(self, locale):
        text = self.help_copy[locale]
        url = SITE + "/" + locale + "/help"
        route = self.route_copy[locale]
        questions = [(route["question"], route["answer"], "#compare-two-crabs"), *text["questions"]]
        schema = {"@context": "https://schema.org", "@graph": [
            {"@type": "FAQPage", "@id": url + "#faq", "url": url,
             "name": text["title"], "description": text["description"],
             "inLanguage": self.locales[locale]["lang"],
             "mainEntity": [{"@type": "Question", "name": question,
                             "acceptedAnswer": {"@type": "Answer", "text": answer}}
                            for question, answer, _ in questions]},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Little Nature", "item": SITE + "/" + locale + "/"},
                {"@type": "ListItem", "position": 2, "name": text["title"], "item": url}]}
        ]}
        sections = []
        for question, answer, path in questions:
            target = "/" + locale + "/" + path if path else APP_STORE
            label = self.copy[locale]["studyCards"] if path == "study-cards/" else (
                self.copy[locale]["themes"]["motion"]["title"] if path == "collections/motion/" else (
                    self.locales[locale]["models"] if path else self.copy[locale]["appCta"]))
            if path == "#compare-two-crabs":
                label = route["title"]
            sections.append(f'<section class="help-answer"><h2>{esc(question)}</h2><p>{esc(answer)}</p>'
                            f'<a href="{esc(target)}">{esc(label)}</a></section>')
        return self.head(locale, "help", text["title"] + " | Little Nature", text["description"], schema) + self.header(locale, "help") + f"""
    <article class="help-content">
      <section class="catalog-intro"><div><h1>{esc(text['title'])}</h1><p>{esc(text['description'])}</p></div></section>
      {''.join(sections)}
      <p>{esc(text['contact'])} cameoshell09@gmail.com</p>
    </article>{self.footer(locale)}</main>{self.runtime([], locale, 'help')}</body></html>"""
