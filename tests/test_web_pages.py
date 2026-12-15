from __future__ import annotations

import os
import sys
from pathlib import Path
from types import FunctionType

import pytest
from bs4 import BeautifulSoup

pytestmark = pytest.mark.integration


ROOT = Path(__file__).resolve().parents[1]
WEB_ROOT = ROOT / "web"
if str(WEB_ROOT) not in sys.path:
    sys.path.insert(0, str(WEB_ROOT))

django = pytest.importorskip("django")


CORE_TEMPLATE_ROOT = WEB_ROOT / "core" / "templates" / "core"
CORE_PARTIAL_ROOT = CORE_TEMPLATE_ROOT / "partials"
ANALYSIS_TEMPLATE_ROOT = WEB_ROOT / "analysis" / "templates" / "analysis"
DATA_TOOLS_TEMPLATE_ROOT = WEB_ROOT / "data_tools" / "templates" / "data_tools"


@pytest.fixture()
def client():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "web.settings")
    django.setup()
    from django.test import Client

    return Client()


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/analyse/",
        "/analyse/prompts/",
        "/analyse/prompts/neu/",
        "/analyse/starten/",
        "/analyse/antworten/",
        "/analyse/sitzungen/",
        "/analyse/sitzungen/does-not-exist/",
        "/analyse/jobs/",
        "/analyse/jobs/does-not-exist/",
        "/daten/",
        "/daten/fetch/",
        "/daten/build/",
        "/daten/vektor/",
        "/daten/status/",
        "/daten/jobs/status/",
        "/veroeffentlichung/",
        "/suche/",
        "/einstellungen/",
        "/service/",
        "/service/wartung/",
        "/service/einstellungen/",
    ],
)
def test_analysis_pages_load(path: str, client) -> None:
    response = client.get(path)

    assert response.status_code == 200


@pytest.mark.parametrize("name,value", [
    ("RATSI_QDRANT_MODE", "unknown"),
    ("RATSI_QDRANT_URL", "http://user:secret@example.test:invalid"),
])
def test_invalid_qdrant_settings_keep_status_and_search_pages_available(client, monkeypatch, name, value):
    from search import services as search_services

    monkeypatch.setenv(name, value)
    monkeypatch.setattr(search_services, "_semantic_search_dependency_error", lambda: "")
    for path in ("/daten/status/", "/daten/vektor/", "/suche/?q=Schule"):
        response = client.get(path)
        assert response.status_code == 200
        assert "secret" not in response.content.decode("utf-8")


@pytest.mark.parametrize("state", ["bereit", "fehlt", "unvollstaendig", "inkompatibel", "settings"])
def test_data_status_api_includes_shared_model_inventory(client, tmp_path, monkeypatch, state):
    from core.services import status as status_service
    from data_tools import services as data_services
    from test_embedding_model_status import _mock_library_versions, _write_inventory

    monkeypatch.setenv("RATSI_MODELS_DIR", str(tmp_path / "models"))
    monkeypatch.setattr(status_service, "probe_qdrant", lambda connection: {
        "state": "unavailable", "available": False, "message": "Qdrant nicht erreichbar",
    })
    if state != "fehlt":
        manifest = _write_inventory(tmp_path / "models")
        _mock_library_versions(monkeypatch, manifest)
    if state == "unvollstaendig":
        (tmp_path / "models/dense_model/snapshot/model.safetensors").unlink()
    elif state == "inkompatibel":
        monkeypatch.setattr("src.config.embedding_model_status.version", lambda name: "changed")
    elif state == "settings":
        monkeypatch.setenv("RATSI_MODELS_DIR", " ")

    response = client.get("/daten/status/")

    assert response.status_code == 200
    status = response.json()["status"]
    models = status["embedding_models"]
    assert models == data_services.embedding_model_status()
    assert models["status"] == ("inkompatibel" if state == "settings" else state)
    assert set(models["components"]) == {"dense_model", "tokenizer", "sparse_model"}
    assert status["qdrant_state"] == "unavailable"
    assert "last_check" not in models  # Job evidence is added in M6.8.


def test_model_service_facade_does_not_query_qdrant(tmp_path, monkeypatch):
    from core.services import status as status_service
    from data_tools import services as data_services

    monkeypatch.setenv("RATSI_MODELS_DIR", str(tmp_path / "missing_models"))

    def reject_probe(*args, **kwargs):
        raise AssertionError("Model-only status must not query Qdrant")

    monkeypatch.setattr(status_service, "probe_qdrant", reject_probe)
    assert data_services.embedding_model_status()["status"] == "fehlt"
    assert not (tmp_path / "missing_models").exists()


def test_local_model_check_form_and_post_use_existing_job(client, monkeypatch):
    from data_tools import views
    from core.service_jobs import ServiceJob
    import sys

    captured = []

    def start_job(action, command, cwd):
        captured.append((action, command, cwd))
        return ServiceJob("model-check-123", action, command)

    monkeypatch.setattr(views.service_jobs, "start_service_job", start_job)
    page = client.get("/service/wartung/")
    soup = BeautifulSoup(page.content, "html.parser")
    form = soup.select_one('#embedding-model-status input[value="check_embedding_models"]').find_parent("form")
    assert form["method"] == "post"
    assert form.select_one('input[name="csrfmiddlewaretoken"]')
    assert form.select_one("button").get_text(strip=True) == "Lokal prüfen"

    response = client.post("/service/wartung/", {"action": "check_embedding_models"})

    assert response.status_code == 302
    assert response.headers["Location"] == "/service/jobs/model-check-123/"
    assert captured == [(
        "check_embedding_models",
        [sys.executable, "scripts/prepare_embedding_models.py", "--check", "--json"],
        views.services.REPO_ROOT,
    )]


@pytest.mark.parametrize("data", [
    {"action": "check_embedding_models", "model_id": "other/model"},
    {"action": "check_embedding_models", "download": "1"},
    {"action": ["build_vector_index", "check_embedding_models"]},
])
def test_local_model_check_rejects_manipulated_post(client, monkeypatch, data):
    from data_tools import views

    def reject_start(*args, **kwargs):
        raise AssertionError("Invalid model-check POST must not start a job")

    monkeypatch.setattr(views.service_jobs, "start_service_job", reject_start)
    response = client.post("/service/wartung/", data)
    assert response.status_code == 200
    assert "Modellprüfung" in response.content.decode()


def test_local_model_check_requires_csrf(client, monkeypatch):
    from django.test import Client
    from data_tools import views
    from core.service_jobs import ServiceJob

    strict_client = Client(enforce_csrf_checks=True)
    starts = []

    def start_job(action, command, cwd):
        starts.append(action)
        return ServiceJob("csrf-model-check", action, command)

    monkeypatch.setattr(views.service_jobs, "start_service_job", start_job)
    assert strict_client.post("/service/wartung/", {"action": "check_embedding_models"}).status_code == 403
    assert not starts
    page = strict_client.get("/service/wartung/")
    token = BeautifulSoup(page.content, "html.parser").select_one('input[name="csrfmiddlewaretoken"]')["value"]
    response = strict_client.post("/service/wartung/", {"action": "check_embedding_models", "csrfmiddlewaretoken": token})
    assert response.status_code == 302
    assert starts == ["check_embedding_models"]


@pytest.mark.parametrize("state", ["bereit", "fehlt", "unvollstaendig", "inkompatibel", "settings"])
def test_maintenance_page_displays_verified_model_components(client, tmp_path, monkeypatch, state):
    from core.services import status as status_service
    from data_tools import services as data_services
    from src.config import embedding_model_status as model_status
    from test_embedding_model_status import _mock_library_versions, _write_inventory

    monkeypatch.setenv("RATSI_MODELS_DIR", str(tmp_path / "models"))
    monkeypatch.setattr(status_service, "probe_qdrant", lambda connection: {
        "state": "unavailable", "available": False, "message": "Qdrant nicht erreichbar",
    })
    monkeypatch.setattr(data_services, "vector_index_status", lambda: {})
    monkeypatch.setattr(data_services, "landkreis_vector_index_status", lambda: {})
    if state != "fehlt":
        manifest = _write_inventory(tmp_path / "models")
        _mock_library_versions(monkeypatch, manifest)
    if state == "unvollstaendig":
        (tmp_path / "models/dense_model/snapshot/model.safetensors").unlink()
    elif state == "inkompatibel":
        monkeypatch.setattr(model_status, "version", lambda name: "changed")
    elif state == "settings":
        monkeypatch.setenv("RATSI_MODELS_DIR", " ")
    original_load = model_status.load_and_validate_model_inventory
    checks = []

    def record_check(path, *, deep=False):
        checks.append(deep)
        return original_load(path, deep=deep)

    def reject_job(*args, **kwargs):
        raise AssertionError("Model display must not start a service job")

    monkeypatch.setattr(model_status, "load_and_validate_model_inventory", record_check)
    monkeypatch.setattr("core.service_jobs.start_service_job", reject_job)
    response = client.get("/service/wartung/")

    assert response.status_code == 200
    assert checks == ([] if state == "settings" else [False])
    panel = BeautifulSoup(response.content, "html.parser").select_one("#embedding-model-status")
    assert panel.select_one("[data-service-status-refresh]")
    assert len(panel.select("[data-model-component]")) == 3
    expected = "inkompatibel" if state == "settings" else state.replace("unvollstaendig", "unvollständig")
    assert panel.select_one('[data-model-field="status"]').get_text(strip=True) == expected
    for component in panel.select("[data-model-component]"):
        name = component["data-model-component"]
        assert component.select_one("h3").get_text() in {"Harrier", "Tokenizer", "BM25"}
        revision = component.select_one(f'[data-model-field="components.{name}.prepared_revision"]')
        readiness = component.select_one(f'[data-model-field="components.{name}.status"]')
        if state == "bereit":
            assert revision.get_text(strip=True) == getattr(manifest, name).resolved_revision
            assert readiness.get_text(strip=True) == "bereit"
            assert "status-ok" in readiness["class"]
        else:
            assert revision.get_text(strip=True) == "Nicht verifiziert"
            assert readiness.get_text(strip=True) == "Nicht einzeln verifiziert"
            assert "status-ok" not in readiness["class"]
    assert "Letzte Prüfung" not in panel.get_text()
    if state == "fehlt":
        assert not (tmp_path / "models").exists()


def test_nested_pages_use_absolute_static_urls(client) -> None:
    response = client.get("/analyse/starten/")
    content = response.content.decode("utf-8")

    assert 'href="/static/core/css/base.css?v=' in content
    assert 'src="/static/core/js/service_status.js?v=ri-status"' in content
    assert 'src="/static/core/js/navigation.js"' in content
    assert 'href="static/' not in content
    assert 'src="static/' not in content


def test_templates_are_kept_in_their_feature_apps() -> None:
    core_templates = {
        path.relative_to(WEB_ROOT / "core" / "templates").as_posix()
        for path in (WEB_ROOT / "core" / "templates").rglob("*.html")
    }
    analysis_templates = {path.name for path in ANALYSIS_TEMPLATE_ROOT.glob("*.html")}
    analysis_partials = {path.name for path in (ANALYSIS_TEMPLATE_ROOT / "partials").glob("*.html")}
    data_templates = {path.name for path in DATA_TOOLS_TEMPLATE_ROOT.glob("*.html")}

    assert core_templates == {
        "base.html",
        "core/dashboard.html",
        "core/partials/calendar_notice.html",
        "core/partials/dashboard_sessions.html",
        "core/partials/data_status_panel.html",
        "core/partials/form_field.html",
        "core/partials/job_panel.html",
        "core/partials/job_status_class.html",
        "core/partials/messages.html",
        "core/partials/navigation.html",
        "core/partials/panel_header.html",
        "core/partials/script_form.html",
        "core/partials/service_result.html",
        "core/partials/service_status.html",
        "core/ri/catalogue_error.html",
        "core/ri/data_status.html",
        "core/ri/header.html",
        "core/ri/job.html",
        "core/ri/note_button.html",
        "core/ri/note_form.html",
        "core/ri/scripts.html",
        "core/ri/session_actions.html",
        "core/ri/status.html",
        "core/ri/status_class.html",
        "core/ri_placeholder.html",
    }
    assert {
        "analysis_start.html",
        "answer_reader.html",
        "index.html",
        "job_detail.html",
        "job_list.html",
        "prompt_template_form.html",
        "prompt_templates.html",
        "session_detail.html",
        "session_list.html",
    }.issubset(analysis_templates)
    assert {"job_table.html", "session_table.html"}.issubset(analysis_partials)
    assert {
        "index.html",
        "service_build.html",
        "service_fetch.html",
        "service_vector.html",
        "service_job_detail.html",
    }.issubset(data_templates)


def test_core_views_only_expose_core_pages() -> None:
    from core import views

    public_views = {
        name
        for name, value in vars(views).items()
        if isinstance(value, FunctionType) and value.__module__ == views.__name__ and not name.startswith("_")
    }

    assert public_views == {"dashboard"}


def test_main_navigation_is_in_shared_layout(client) -> None:
    response = client.get("/")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Ratsi Melle" in content
    assert "Lokale Arbeitsoberfläche" in content
    assert "Dashboard" in content
    for label in ("Übersicht", "Bürgerinformation", "Ratsbereich", "Landkreis", "Erweiterungen", "Einstellungen"):
        assert label in content
    nav = BeautifulSoup(content, "html.parser").select_one(".main-nav")
    assert "Veröffentlichung" not in nav.get_text()
    assert "Lokale Entwicklungsoberfläche" in content
    assert 'class="skip-link" href="#main-content"' in content
    assert 'class="nav-toggle" type="button"' in content
    assert 'aria-controls="main-navigation"' in content


def test_navigation_dropdowns_have_expected_links(client) -> None:
    response = client.get("/")
    soup = BeautifulSoup(response.content.decode("utf-8"), "html.parser")

    labels = {
        menu.select_one(".nav-menu-label").get_text(strip=True): [
            link.get_text(strip=True) for link in menu.select(".nav-dropdown a")
        ]
        for menu in soup.select(".main-nav .nav-menu")
    }

    assert list(labels) == ["Übersicht", "Bürgerinformation", "Ratsbereich", "Landkreis", "Erweiterungen", "Einstellungen"]
    assert "Sitzungen" in labels["Bürgerinformation"]
    assert "Zugang" in labels["Ratsbereich"]
    assert "Analysejobs" in labels["Erweiterungen"]
    assert "Wartungsjobs" in labels["Einstellungen"]
    assert all(
        menu.select_one(".nav-menu-label").get("aria-haspopup") == "true"
        for menu in soup.select(".main-nav .nav-menu")
    )


def test_service_overview_separates_maintenance_jobs_and_links_settings(client, monkeypatch):
    from core.service_jobs import ServiceJob
    from data_tools import views
    from django.urls import reverse

    jobs = [ServiceJob(f"build-{i}", "build_vector_index", []) for i in range(21)]
    jobs.append(ServiceJob("legacy-check", "inspect_legacy_index", []))
    monkeypatch.setattr(views.service_jobs, "list_service_jobs", lambda **kwargs: jobs)
    service = BeautifulSoup(client.get("/service/").content, "html.parser")
    data = BeautifulSoup(client.get("/daten/").content, "html.parser")
    assert reverse("settings_ui:index") == "/service/einstellungen/"
    assert service.select_one('main a[href="/service/einstellungen/"]')
    assert service.select_one('main a[href="/service/jobs/legacy-check/"]')
    assert not service.select_one('main a[href="/daten/jobs/build-0/"]')
    assert data.select_one('main a[href="/daten/jobs/build-0/"]')
    assert not data.select_one('main a[href$="/legacy-check/"]')


@pytest.mark.parametrize("path,action", [
    ("/daten/vektor/", "inspect_legacy_index"),
    ("/daten/vektor/", "check_embedding_models"),
    ("/daten/vektor/", "prepare_embedding_models"),
    ("/service/wartung/", "build_vector_index"),
    ("/service/wartung/", "build_landkreis_vector_index"),
])
def test_build_and_maintenance_posts_stay_in_their_own_area(client, monkeypatch, path, action):
    from data_tools import views
    monkeypatch.setattr(views.service_jobs, "start_service_job", lambda *args, **kwargs: pytest.fail("Wrong-area job started"))
    response = client.post(path, {"action": action})
    assert response.status_code == 200
    soup = BeautifulSoup(response.content, "html.parser")
    expected_area = "Einstellungen" if path.startswith("/service/") else "Bürgerinformation"
    assert soup.select_one(".nav-menu-label.active").get_text(strip=True) == expected_area
    assert "Einstellungen" in soup.select_one("main").get_text()


@pytest.mark.parametrize("path", ["/daten/jobs/maintenance-test/", "/service/jobs/maintenance-test/"])
def test_existing_maintenance_job_links_open_in_service_area(client, monkeypatch, path):
    from core.service_jobs import ServiceJob
    from data_tools import views
    job = ServiceJob("maintenance-test", "check_embedding_models", [], status="ok")
    monkeypatch.setattr(views.service_jobs, "get_service_job", lambda job_id: job)
    soup = BeautifulSoup(client.get(path).content, "html.parser")
    assert soup.select_one("h1").get_text(strip=True) == "Wartungsjob"
    assert soup.select_one(".nav-menu-label.active").get_text(strip=True) == "Einstellungen"
    assert soup.select_one('main a[href="/service/wartung/"]')


@pytest.mark.parametrize("action,area,prefix", [
    ("check_embedding_models", "service", "/service/jobs/"),
    ("prepare_embedding_models", "service", "/service/jobs/"),
    ("inspect_legacy_index", "service", "/service/jobs/"),
    ("apply_legacy_index", "service", "/service/jobs/"),
    ("build_local_index", "data", "/daten/jobs/"),
    ("build_vector_index", "data", "/daten/jobs/"),
    ("build_landkreis_vector_index", "data", "/daten/jobs/"),
])
def test_active_job_indicator_metadata_uses_matching_workspace(client, monkeypatch, action, area, prefix):
    from core.service_jobs import ServiceJob
    from data_tools import views
    job = ServiceJob("indicator-test", action, [], status="running")
    monkeypatch.setattr(views.service_jobs, "active_service_jobs", lambda: [job])
    monkeypatch.setattr(views.service_jobs, "list_service_jobs", lambda **kwargs: [job])
    response = client.get("/daten/jobs/status/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["active"] == [{**job.to_dict(), "area": area, "detail_url": prefix + job.job_id + "/"}]
    assert payload["recent"] == [job.to_dict()]


@pytest.mark.parametrize(
    ("path", "active_label"),
    [
        ("/", "Übersicht"),
        ("/analyse/", "Erweiterungen"),
        ("/daten/", "Bürgerinformation"),
        ("/veroeffentlichung/", "Erweiterungen"),
        ("/suche/", "Bürgerinformation"),
        ("/einstellungen/", "Einstellungen"),
        ("/service/", "Einstellungen"),
        ("/service/wartung/", "Einstellungen"),
        ("/service/einstellungen/", "Einstellungen"),
    ],
)
def test_active_navigation_matches_section(path: str, active_label: str, client) -> None:
    response = client.get(path)
    soup = BeautifulSoup(response.content.decode("utf-8"), "html.parser")
    active_items = [item.get_text(strip=True) for item in soup.select(".nav-menu-label.active")]

    assert response.status_code == 200
    assert active_items == [active_label]
    assert soup.select_one('.nav-menu-label[aria-current="page"]').get_text(strip=True) == active_label


def test_settings_page_exposes_huggingface_token_form(client, monkeypatch) -> None:
    from settings_ui import views

    monkeypatch.setattr(views, "key_source", lambda provider_id: "nicht gesetzt")

    response = client.get("/einstellungen/")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Hugging Face Token" in content
    assert 'name="provider_id" value="huggingface"' in content
    assert 'type="password" name="token"' in content
    assert "HF_TOKEN oder HUGGING_FACE_HUB_TOKEN" in content


def test_settings_page_saves_huggingface_token(client, monkeypatch) -> None:
    from settings_ui import views

    saved = {}
    monkeypatch.setattr(views, "set_api_key", lambda provider_id, token: saved.update({provider_id: token}))
    monkeypatch.setattr(views, "key_source", lambda provider_id: "keychain" if provider_id in saved else "nicht gesetzt")

    response = client.post(
        "/einstellungen/",
        {
            "action": "save_token",
            "provider_id": "huggingface",
            "token": "hf_test_token",
        },
    )
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert saved == {"huggingface": "hf_test_token"}
    assert "Hugging Face-Token gespeichert" in content
    assert "hf_test_token" not in content


def test_settings_page_deletes_huggingface_token(client, monkeypatch) -> None:
    from settings_ui import views

    deleted = []
    monkeypatch.setattr(views, "delete_api_key", lambda provider_id: deleted.append(provider_id))
    monkeypatch.setattr(views, "key_source", lambda provider_id: "nicht gesetzt")

    response = client.post(
        "/einstellungen/",
        {
            "action": "delete_token",
            "provider_id": "huggingface",
        },
    )
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert deleted == ["huggingface"]
    assert "Hugging Face-Token gelöscht" in content


def test_job_indicator_is_hidden_without_active_job(client) -> None:
    response = client.get("/")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert 'id="job-indicator"' in content
    assert 'id="job-indicator" href="/daten/" hidden' in content


def test_analysis_start_page_loads_for_session(client) -> None:
    response = client.get("/analyse/starten/?session_id=does-not-exist")

    assert response.status_code == 200
    assert "Sitzung vorbereiten" in response.content.decode("utf-8")


def test_session_list_filters_and_paginates(client, monkeypatch) -> None:
    from analysis import views

    sessions = [
        {
            "session_id": str(index),
            "date": "2026-03-11" if index < 25 else "2025-03-11",
            "display_date": "11.03.2026",
            "committee": "Rat" if index % 2 == 0 else "Ausschuss",
            "meeting_name": f"Sitzung {index}",
            "location": "Melle",
        }
        for index in range(30)
    ]
    monkeypatch.setattr(views.services, "list_sessions", lambda: sessions)

    filtered = client.get("/analyse/sitzungen/?q=Sitzung&committee=Rat&year=2026")
    second_page = client.get("/analyse/sitzungen/?q=Sitzung&page=2")
    filtered_content = filtered.content.decode("utf-8")
    second_page_content = second_page.content.decode("utf-8")

    assert filtered.status_code == 200
    assert "13 Sitzungen gefunden" in filtered_content
    assert 'value="Rat" selected' in filtered_content
    assert 'value="2026" selected' in filtered_content
    assert second_page.status_code == 200
    assert "Seite 2 von 2" in second_page_content
    assert "?q=Sitzung&amp;page=1" in second_page_content


def test_job_list_filters_status_and_uses_display_labels(client, monkeypatch) -> None:
    from analysis import views

    jobs = [
        {
            "job_id": f"job-{index}",
            "session_id": "7123",
            "purpose": "Sitzung vorbereiten",
            "model_name": "demo",
            "status": "done" if index % 2 == 0 else "error",
            "display_status": "abgeschlossen" if index % 2 == 0 else "fehlgeschlagen",
            "sources": [],
        }
        for index in range(6)
    ]
    monkeypatch.setattr(views.services, "list_analysis_outputs", lambda: jobs)

    response = client.get("/analyse/jobs/?q=7123&status=error")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "3 Analysejobs gefunden" in content
    assert 'value="error" selected' in content
    assert "fehlgeschlagen" in content
    assert "abgeschlossen" in content  # Status filter option remains available.


def test_search_page_renders_document_results(client, monkeypatch) -> None:
    from search import views

    monkeypatch.setattr(
        views.services,
        "search_semantic_documents",
        lambda _query, source="ratsinfo", **_filters: {
            "results": [
                {
                    "rank": 1,
                    "display_score": "0.0328",
                    "session_id": "7123",
                    "display_date": "11.03.2026",
                    "date": "2026-03-11",
                    "committee": "Rat",
                    "meeting_name": "Ratssitzung",
                    "agenda_item": "Oe 7",
                    "title": "Windkraft in Riemsloh",
                    "document_type": "beschlussvorlage",
                    "display_type": "beschlussvorlage",
                    "snippet": "Windkraft wird in Riemsloh beraten.",
                }
            ],
            "error": "",
            "warning": "Ergebnisse stammen aus der hybriden Vektorsuche.",
        },
    )

    response = client.get("/suche/?q=windkraft")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Vektortreffer" in content
    assert "0.0328" in content
    assert "Windkraft in Riemsloh" in content
    assert "/analyse/sitzungen/7123/" in content
    assert "Windkraft wird in Riemsloh beraten." in content
    assert 'name="date_from"' in content
    assert 'name="committee"' in content
    assert '<option value="ratsinfo" selected>Ratsinfo</option>' in content


def test_search_passage_links_to_original_pdf_page(client, monkeypatch) -> None:
    from search import views

    monkeypatch.setattr(views.services, "search_semantic_documents", lambda *args, **kwargs: {
        "results": [{"session_id": "6739", "sqlite_document_id": 42,
                     "title": "Feuerwehrhaus", "date": "2025-06-18",
                     "page_start": 14, "snippet": "Baukosten"}],
        "error": "", "warning": "",
    })
    response = client.get("/suche/?q=Feuerwehrhaus")
    content = response.content.decode("utf-8")
    assert response.status_code == 200
    assert "/analyse/sitzungen/6739/dokumente/42/pdf/#page=14" in content
    assert "Fundstelle: Seite 14" in content


def test_search_page_renders_landkreis_results_without_session_links(client, monkeypatch) -> None:
    from search import views

    captured = {}

    def fake_search(query, source="ratsinfo", **_filters):
        captured["query"] = query
        captured["source"] = source
        captured["committee"] = _filters.get("committee")
        captured["document_type"] = _filters.get("document_type")
        return {
            "results": [
                {
                    "rank": 1,
                    "display_score": "0.0400",
                    "display_date": "11.03.2026",
                    "date": "2026-03-11",
                    "source": "amtsblaetter",
                    "title": "Amtsblatt 10",
                    "document_title": "PDF Anlage",
                    "url": "https://example.test/a.pdf",
                    "local_path": "/tmp/a.pdf",
                }
            ],
            "error": "",
            "warning": "Ergebnisse stammen aus der hybriden Landkreis-Vektorsuche.",
        }

    monkeypatch.setattr(views.services, "search_semantic_documents", fake_search)

    response = client.get(
        "/suche/?q=Melle&source=landkreis&committee=Rat&document_type=vorlage"
    )
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert captured == {
        "query": "Melle",
        "source": "landkreis",
        "committee": "",
        "document_type": "",
    }
    assert '<option value="landkreis" selected>Landkreis</option>' in content
    assert "amtsblaetter" in content
    assert "Amtsblatt 10" in content
    assert "PDF Anlage" in content
    assert "/analyse/sitzungen/7123/" not in content


def test_session_detail_links_document_source_to_session_page(client, monkeypatch) -> None:
    from analysis import views

    monkeypatch.setattr(
        views.services,
        "get_session",
        lambda _session_id: {
            "session_id": "7123",
            "date": "2026-03-11",
            "display_date": "11.03.2026",
            "committee": "Rat",
            "meeting_name": "Ratssitzung",
            "location": "Rathaus",
            "detail_url": "https://example.test/si0057.asp",
            "source_status": {"document_count": 1, "available_count": 1, "missing_count": 0},
            "agenda_items": [],
            "documents": [
                {
                    "id": 4,
                    "agenda_item": "Oe 7",
                    "title": "Windkraft in Riemsloh",
                    "document_type": "beschlussvorlage",
                    "display_type": "beschlussvorlage",
                    "url": "https://example.test/do.asp",
                    "pdf_view_available": True,
                }
            ],
        },
    )

    response = client.get("/analyse/sitzungen/7123/")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert 'href="https://example.test/si0057.asp">Sitzung</a>' in content
    assert 'href="/analyse/sitzungen/7123/dokumente/4/pdf/" target="_blank"' in content
    assert "PDF öffnen" in content
    assert "https://example.test/do.asp" not in content
    assert "ri-bookmark" not in content


def test_document_pdf_view_streams_local_pdf(client, monkeypatch, tmp_path) -> None:
    from analysis import views

    pdf_path = tmp_path / "vorlage.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n%%EOF\n")
    monkeypatch.setattr(
        views.services,
        "get_local_pdf_document",
        lambda _session_id, _document_id: {
            "path": pdf_path,
            "title": "Vorlage",
            "content_type": "application/pdf",
        },
    )

    response = client.get("/analyse/sitzungen/7123/dokumente/4/pdf/")

    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response["Content-Disposition"] == 'inline; filename="vorlage.pdf"'


def test_analysis_start_explains_session_document_transfer(client, monkeypatch) -> None:
    from analysis import views

    session = {
        "session_id": "7123",
        "date": "2026-03-11",
        "display_date": "11.03.2026",
        "committee": "Rat",
        "meeting_name": "Ratssitzung",
        "source_status": {"available_count": 2, "document_count": 3},
        "agenda_items": [
            {
                "number": "Oe 1",
                "title": "Mit Dokument",
                "analysis_document_count": 2,
                "has_analysis_documents": True,
                "decision": "angenommen",
            },
            {
                "number": "Oe 2",
                "title": "Ohne Dokument",
                "analysis_document_count": 0,
                "has_analysis_documents": False,
                "decision": "",
            },
        ],
    }
    monkeypatch.setattr(views.services, "get_session", lambda _session_id: session)
    monkeypatch.setattr(views.services, "list_sessions", lambda: [session])

    response = client.get("/analyse/starten/?session_id=7123")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Quellen und Nutzung" in content
    assert "Die Analysegrundlage enthält Sitzungsdaten" in content
    assert "2 von 3 lokalen Dokumenten verfügbar" in content
    assert "0 analysierbare Dokumente" in content
    assert "nicht auswählbar" in content
    assert 'value="Oe 2" disabled' in content

    assert 'id="analysis-start-submit"' in content
    assert "Analyse wurde gestartet" in content
    assert 'aria-live="polite"' in content
    assert 'src="/static/core/js/analysis_start.js"' in content
    assert "TOP analysieren" in content
    assert "ChatGPT Plus kann nicht direkt über die API genutzt werden" in content
    assert 'value="meeting_briefing" selected' in content
    assert 'value="none" selected' in content
    assert 'placeholder="gpt-5.6-luna"' in content


def test_analysis_start_scope_switch_filters_prompt_templates(client, monkeypatch) -> None:
    from analysis import views

    session = {
        "session_id": "7123",
        "date": "2026-03-11",
        "display_date": "11.03.2026",
        "committee": "Rat",
        "meeting_name": "Ratssitzung",
        "source_status": {"available_count": 1, "document_count": 1},
        "agenda_items": [],
    }
    templates_by_scope = {
        "session": [
            {
                "id": "session_tpl",
                "label": "Session Vorlage",
                "is_active": True,
                "prompt_text": "Session Prompt",
            }
        ],
        "tops": [
            {
                "id": "tops_tpl",
                "label": "TOP Vorlage",
                "is_active": True,
                "prompt_text": "TOP Prompt",
            }
        ],
    }

    monkeypatch.setattr(views.services, "get_session", lambda _session_id: session)
    monkeypatch.setattr(views.services, "list_sessions", lambda: [session])
    monkeypatch.setattr(
        views.services,
        "list_prompt_templates",
        lambda scope="": templates_by_scope.get(scope, []),
    )
    monkeypatch.setattr(
        views.services,
        "get_prompt_template",
        lambda template_id: next(
            (
                template
                for templates in templates_by_scope.values()
                for template in templates
                if template["id"] == template_id
            ),
            None,
        ),
    )

    response = client.get("/analyse/starten/?session_id=7123&scope=session&template_id=session_tpl")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Session Vorlage" in content
    assert "TOP Vorlage" not in content
    assert 'value="meeting_briefing" selected' in content
    assert 'href="/analyse/starten/?session_id=7123&amp;scope=session"' in content
    assert 'src="/static/core/js/analysis_start.js"' in content

    response = client.get("/analyse/starten/?session_id=7123&scope=tops")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "TOP Vorlage" in content
    assert "Session Vorlage" not in content
    assert 'value="top_deep_dive" selected' in content
    assert 'href="/analyse/starten/?session_id=7123&amp;scope=tops"' in content
    assert 'value="session_tpl" selected' not in content


def test_analysis_start_post_redirects_to_created_job(client, monkeypatch) -> None:
    from analysis import views

    monkeypatch.setattr(
        views.services,
        "run_analysis_from_form",
        lambda _data: ({"job_id": 99}, []),
    )
    monkeypatch.setattr(
        views.services,
        "canonical_analysis_job_id",
        lambda _result: "7",
    )

    response = client.post(
        "/analyse/starten/",
        {
            "session_id": "7123",
            "scope": "session",
            "purpose": "content_analysis",
            "prompt_text": "Analysiere die Sitzung.",
            "provider_id": "none",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/analyse/jobs/7/"


def test_prompt_template_management_create_edit_duplicate_deactivate(client, monkeypatch, tmp_path) -> None:
    from analysis import services

    example_path = tmp_path / "prompt_templates.example.json"
    example_path.write_text('{"templates": []}\n', encoding="utf-8")
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_PATH", tmp_path / "private" / "prompt_templates.json")
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_EXAMPLE", example_path)

    response = client.get("/analyse/prompts/")
    assert response.status_code == 200
    assert "Prompt-Vorlagen" in response.content.decode("utf-8")

    response = client.post(
        "/analyse/prompts/neu/",
        {
            "id": "session_test",
            "label": "Session Test",
            "scope": "session",
            "description": "Beschreibung",
            "prompt_text": "Analysiere {{session_title}}.",
            "variables": "session_title",
            "visibility": "private",
            "is_active": "1",
        },
    )
    assert response.status_code == 302

    response = client.post(
        "/analyse/prompts/session_test/",
        {
            "label": "Session Test 2",
            "scope": "session",
            "description": "Beschreibung",
            "prompt_text": "Analysiere {{session_title}} fuer {{analysis_goal}}.",
            "variables": "session_title, analysis_goal",
            "visibility": "private",
            "is_active": "1",
        },
    )
    assert response.status_code == 302

    response = client.get("/analyse/prompts/session_test/duplizieren/")
    assert response.status_code == 302
    assert services.get_prompt_template("session_test_copy") is None

    response = client.post("/analyse/prompts/session_test/duplizieren/")
    assert response.status_code == 302
    assert services.get_prompt_template("session_test_copy") is not None

    response = client.post("/analyse/prompts/session_test/deaktivieren/")
    assert response.status_code == 302
    assert services.get_prompt_template("session_test")["is_active"] is False


def test_prompt_template_list_handles_invalid_store(client, monkeypatch, tmp_path) -> None:
    from analysis import services

    template_path = tmp_path / "private" / "prompt_templates.json"
    template_path.parent.mkdir(parents=True)
    template_path.write_text("{not json", encoding="utf-8")
    example_path = tmp_path / "prompt_templates.example.json"
    example_path.write_text('{"templates": []}\n', encoding="utf-8")
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_PATH", template_path)
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_EXAMPLE", example_path)

    response = client.get("/analyse/prompts/")

    assert response.status_code == 200
    assert "Prompt-Vorlagen" in response.content.decode("utf-8")


def test_analysis_start_handles_invalid_prompt_template_store(client, monkeypatch, tmp_path) -> None:
    from analysis import services

    template_path = tmp_path / "private" / "prompt_templates.json"
    template_path.parent.mkdir(parents=True)
    template_path.write_text("{not json", encoding="utf-8")
    example_path = tmp_path / "prompt_templates.example.json"
    example_path.write_text('{"templates": []}\n', encoding="utf-8")
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_PATH", template_path)
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_EXAMPLE", example_path)

    response = client.get("/analyse/starten/")

    assert response.status_code == 200
    assert "KI-Analyse starten" in response.content.decode("utf-8")


def test_prompt_template_create_post_handles_invalid_store(client, monkeypatch, tmp_path) -> None:
    from analysis import services

    template_path = tmp_path / "private" / "prompt_templates.json"
    template_path.parent.mkdir(parents=True)
    template_path.write_text("{not json", encoding="utf-8")
    example_path = tmp_path / "prompt_templates.example.json"
    example_path.write_text('{"templates": []}\n', encoding="utf-8")
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_PATH", template_path)
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_EXAMPLE", example_path)

    response = client.post(
        "/analyse/prompts/neu/",
        {
            "label": "Kaputte Vorlage",
            "scope": "session",
            "description": "",
            "prompt_text": "Analysiere {{session_title}}.",
            "variables": "session_title",
            "visibility": "private",
            "is_active": "1",
        },
    )
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Prompt-Vorlagen konnten nicht gelesen werden" in content


def test_prompt_template_edit_post_handles_invalid_store(client, monkeypatch, tmp_path) -> None:
    from analysis import services

    template_path = tmp_path / "private" / "prompt_templates.json"
    template_path.parent.mkdir(parents=True)
    template_path.write_text("{not json", encoding="utf-8")
    example_path = tmp_path / "prompt_templates.example.json"
    example_path.write_text('{"templates": []}\n', encoding="utf-8")
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_PATH", template_path)
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_EXAMPLE", example_path)

    response = client.post(
        "/analyse/prompts/kaputt/",
        {
            "label": "Kaputte Vorlage",
            "scope": "session",
            "description": "",
            "prompt_text": "Analysiere {{session_title}}.",
            "variables": "session_title",
            "visibility": "private",
            "is_active": "1",
        },
    )
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Prompt-Vorlagen konnten nicht gelesen werden" in content


def test_prompt_template_edit_get_handles_invalid_store(client, monkeypatch, tmp_path) -> None:
    from analysis import services

    template_path = tmp_path / "private" / "prompt_templates.json"
    template_path.parent.mkdir(parents=True)
    template_path.write_text("{not json", encoding="utf-8")
    example_path = tmp_path / "prompt_templates.example.json"
    example_path.write_text('{"templates": []}\n', encoding="utf-8")
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_PATH", template_path)
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_EXAMPLE", example_path)

    response = client.get("/analyse/prompts/kaputt/")

    assert response.status_code == 200
    assert "Prompt-Vorlage" in response.content.decode("utf-8")


def test_prompt_template_duplicate_post_handles_invalid_store(client, monkeypatch, tmp_path) -> None:
    from analysis import services

    template_path = tmp_path / "private" / "prompt_templates.json"
    template_path.parent.mkdir(parents=True)
    template_path.write_text("{not json", encoding="utf-8")
    example_path = tmp_path / "prompt_templates.example.json"
    example_path.write_text('{"templates": []}\n', encoding="utf-8")
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_PATH", template_path)
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_EXAMPLE", example_path)

    response = client.post("/analyse/prompts/kaputt/duplizieren/")

    assert response.status_code == 302


def test_prompt_template_deactivate_post_handles_invalid_store(client, monkeypatch, tmp_path) -> None:
    from analysis import services

    template_path = tmp_path / "private" / "prompt_templates.json"
    template_path.parent.mkdir(parents=True)
    template_path.write_text("{not json", encoding="utf-8")
    example_path = tmp_path / "prompt_templates.example.json"
    example_path.write_text('{"templates": []}\n', encoding="utf-8")
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_PATH", template_path)
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_EXAMPLE", example_path)

    response = client.post("/analyse/prompts/kaputt/deaktivieren/")

    assert response.status_code == 302


def test_analysis_start_with_template_id_handles_invalid_store(client, monkeypatch, tmp_path) -> None:
    from analysis import services

    template_path = tmp_path / "private" / "prompt_templates.json"
    template_path.parent.mkdir(parents=True)
    template_path.write_text("{not json", encoding="utf-8")
    example_path = tmp_path / "prompt_templates.example.json"
    example_path.write_text('{"templates": []}\n', encoding="utf-8")
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_PATH", template_path)
    monkeypatch.setattr(services, "PROMPT_TEMPLATES_EXAMPLE", example_path)

    response = client.get("/analyse/starten/?template_id=kaputt")

    assert response.status_code == 200
    assert "KI-Analyse starten" in response.content.decode("utf-8")


def test_analysis_start_filters_active_templates_by_scope(client, monkeypatch) -> None:
    from analysis import views

    session = {
        "session_id": "7123",
        "date": "2026-03-11",
        "display_date": "11.03.2026",
        "committee": "Rat",
        "meeting_name": "Ratssitzung",
        "source_status": {"available_count": 1, "document_count": 1},
        "agenda_items": [],
    }
    monkeypatch.setattr(views.services, "get_session", lambda _session_id: session)
    monkeypatch.setattr(views.services, "list_sessions", lambda: [session])
    monkeypatch.setattr(
        views.services,
        "list_prompt_templates",
        lambda scope: [
            {
                "id": "session_active",
                "label": "Aktiv",
                "scope": "session",
                "description": "Aktive Vorlage",
                "prompt_text": "Prompt",
                "is_active": True,
            },
            {
                "id": "session_inactive",
                "label": "Inaktiv",
                "scope": "session",
                "description": "",
                "prompt_text": "Prompt",
                "is_active": False,
            },
        ] if scope == "session" else [],
    )

    response = client.get("/analyse/starten/?session_id=7123")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Aktiv" in content
    assert "Inaktiv" not in content


def test_service_post_starts_background_job(client, monkeypatch) -> None:
    from data_tools import views

    class Job:
        job_id = "abc123"

    monkeypatch.setattr(
        views.services,
        "build_service_command",
        lambda _action, _data: (["python", "scripts/build_bi_local_index.py"], []),
    )
    monkeypatch.setattr(
        views.service_jobs,
        "start_service_job",
        lambda _action, _command, _cwd: Job(),
    )

    response = client.post(
        "/daten/build/",
        {"action": "build_local_index"},
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/daten/jobs/abc123/"


def test_service_build_page_excludes_vector_build(client) -> None:
    response = client.get("/daten/build/")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Lokalen Index bauen" in content
    assert "Online-Index bauen" in content
    assert "Landkreis-Datenbank bauen" in content
    assert "Vektorindex bauen" not in content
    assert "SQLite-Dokumente" not in content


def test_service_fetch_page_includes_landkreis_fetch(client) -> None:
    response = client.get("/daten/fetch/")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Landkreis-Veröffentlichungen laden" in content
    assert 'name="action" value="fetch_landkreis_publications"' in content
    assert "Bekanntmachungen" in content
    assert "Amtsblätter" in content
    assert "Datenwurzel" in content


def test_service_pages_expose_manual_status_refresh(client) -> None:
    response = client.get("/daten/")
    soup = BeautifulSoup(response.content.decode("utf-8"), "html.parser")

    status_panel = soup.select_one('[data-service-status][data-status-url="/daten/status/"]')

    assert response.status_code == 200
    assert status_panel is not None
    assert status_panel.select_one("h2").get_text(strip=True) == "Aktueller Status"
    assert status_panel.select_one("[data-service-status-refresh]").get_text(strip=True) == "Status aktualisieren"
    assert {
        node["data-status-field"]
        for node in status_panel.select("[data-status-field]")
    } == {
        "raw_data_summary",
        "local_index_summary",
        "online_index_summary",
        "qdrant_summary",
    }


def test_service_status_returns_fresh_values(client, monkeypatch) -> None:
    from data_tools import views

    initial = {
        "raw_data_exists": False,
        "raw_data_summary": "fehlt",
        "local_index_exists": False,
        "local_index_summary": "fehlt",
        "online_index_exists": False,
        "online_index_summary": "fehlt",
        "qdrant_exists": False,
        "qdrant_summary": "fehlt",
    }
    refreshed = {
        "raw_data_exists": True,
        "raw_data_summary": "3 Sitzungsordner",
        "local_index_exists": True,
        "local_index_summary": "2 Sitzungen / 4 Dokumente",
        "online_index_exists": False,
        "online_index_summary": "fehlt",
        "qdrant_exists": True,
        "qdrant_summary": "vorhanden",
    }
    status_values = iter((initial, refreshed))
    monkeypatch.setattr(views.services, "service_status", lambda: next(status_values))

    initial_response = client.get("/daten/status/")
    refreshed_response = client.get("/daten/status/")

    assert initial_response.status_code == 200
    assert initial_response.json() == {"status": initial}
    assert refreshed_response.status_code == 200
    assert refreshed_response.json() == {"status": refreshed}


def test_service_vector_page_renders_vector_status(client, monkeypatch) -> None:
    from data_tools import views

    monkeypatch.setattr(
        views.services,
        "vector_index_status",
        lambda: {
            "status": "needs_update",
            "sqlite_document_count": 10,
            "indexable_document_count": 9,
            "indexed_vector_count": 7,
            "missing_vector_count": 2,
            "orphaned_vector_count": 1,
            "coverage_percent": 77.8,
            "build_coverage_percent": 77.8,
            "build_complete_document_count": 7,
            "build_missing_document_count": 2,
            "build_orphaned_document_count": 1,
            "build_passage_count": 70,
            "latest_session_date": "2026-03-11",
            "warnings": ["Vektorindex ist nicht vollstaendig."],
        },
    )
    monkeypatch.setattr(
        views.services,
        "landkreis_vector_index_status",
        lambda: {
            "status": "missing_qdrant",
            "sqlite_document_count": 5,
            "indexable_document_count": 4,
            "indexed_vector_count": 0,
            "missing_vector_count": None,
            "orphaned_vector_count": None,
            "coverage_percent": None,
            "latest_document_date": "2026-04-01",
            "warnings": ["Qdrant-Collection fehlt: landkreis_publications"],
        },
    )

    response = client.get("/daten/vektor/")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Ratsinfo-Vektorindex bauen" in content
    assert "Landkreis-Vektorindex bauen" in content
    assert "Ratsinfo-Vektorstatus" in content
    assert "Fehlende Dokumente indexieren" in content
    assert "Vollständig indexierte Dokumente" in content
    assert "Einstellungen → Wartung" in content
    assert 'id="embedding-model-status"' not in content
    assert 'id="model-job-history"' not in content
    assert 'id="legacy-inspection"' not in content
    assert "Landkreis-Vektorstatus" in content
    assert "SQLite-Dokumente" in content
    assert "10" in content
    assert "5" in content
    assert "77,8 %" in content
    assert "Vektorindex ist nicht vollstaendig." in content
    assert "Qdrant-Collection fehlt: landkreis_publications" in content


def test_build_vector_index_form_starts_existing_service_job(client, monkeypatch) -> None:
    from data_tools import views

    captured = {}

    class Job:
        job_id = "vector123"

    def fake_build_service_command(action, data):
        captured["action"] = action
        captured["limit"] = data.get("limit")
        return (["python", "scripts/build_bi_vector_index.py", "--limit", "25"], [])

    def fake_start_service_job(action, command, cwd):
        captured["job_action"] = action
        captured["command"] = command
        captured["cwd"] = cwd
        return Job()

    monkeypatch.setattr(views.services, "build_service_command", fake_build_service_command)
    monkeypatch.setattr(views.service_jobs, "start_service_job", fake_start_service_job)

    response = client.post(
        "/daten/vektor/",
        {"action": "build_vector_index", "limit": "25"},
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/daten/jobs/vector123/"
    assert captured["action"] == "build_vector_index"
    assert captured["limit"] == "25"
    assert captured["job_action"] == "build_vector_index"
    assert captured["command"] == ["python", "scripts/build_bi_vector_index.py", "--limit", "25"]


def test_landkreis_vector_index_form_starts_service_job(client, monkeypatch) -> None:
    from data_tools import views

    captured = {}

    class Job:
        job_id = "landkreis-vector123"

    def fake_build_service_command(action, data):
        captured["action"] = action
        captured["data_dir"] = data.get("data_dir")
        captured["limit"] = data.get("limit")
        captured["max_text_chars"] = data.get("max_text_chars")
        return (
            [
                "python",
                "scripts/build_landkreis_vector_index.py",
                "--data-dir",
                "/mnt/d/landkreis_osnabrueck",
                "--limit",
                "10",
                "--max-text-chars",
                "3000",
            ],
            [],
        )

    def fake_start_service_job(action, command, cwd):
        captured["job_action"] = action
        captured["command"] = command
        return Job()

    monkeypatch.setattr(views.services, "build_service_command", fake_build_service_command)
    monkeypatch.setattr(views.service_jobs, "start_service_job", fake_start_service_job)

    response = client.post(
        "/daten/vektor/",
        {
            "action": "build_landkreis_vector_index",
            "data_dir": "/mnt/d/landkreis_osnabrueck",
            "limit": "10",
            "max_text_chars": "3000",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/daten/jobs/landkreis-vector123/"
    assert captured["action"] == "build_landkreis_vector_index"
    assert captured["data_dir"] == "/mnt/d/landkreis_osnabrueck"
    assert captured["limit"] == "10"
    assert captured["max_text_chars"] == "3000"
    assert captured["job_action"] == "build_landkreis_vector_index"
    assert captured["command"] == [
        "python",
        "scripts/build_landkreis_vector_index.py",
        "--data-dir",
        "/mnt/d/landkreis_osnabrueck",
        "--limit",
        "10",
        "--max-text-chars",
        "3000",
    ]


def test_service_post_requires_csrf_when_enforced(monkeypatch) -> None:
    from django.test import Client

    from data_tools import views

    monkeypatch.setattr(
        views.services,
        "build_service_command",
        lambda _action, _data: (["python", "scripts/build_bi_local_index.py"], []),
    )

    response = Client(enforce_csrf_checks=True).post(
        "/daten/build/",
        {
            "action": "build_local_index",
            "refresh_existing": "1",
        },
    )

    assert response.status_code == 403


def test_service_job_status_detail_returns_live_output(client, monkeypatch) -> None:
    from data_tools import views

    class Job:
        def to_dict(self):
            return {
                "job_id": "abc123",
                "action": "build_local_index",
                "status": "running",
                "output": "Zeile 1\nZeile 2",
                "exit_code": None,
                "started_at": "01.01.2026 10:00:00",
                "finished_at": "",
            }

    monkeypatch.setattr(views.service_jobs, "get_service_job", lambda _job_id: Job())

    response = client.get("/daten/jobs/abc123/status/")
    payload = response.json()

    assert response.status_code == 200
    assert payload["job"]["output"] == "Zeile 1\nZeile 2"
    assert payload["job"]["status"] == "running"


def test_service_job_detail_exposes_live_update_hooks(client, monkeypatch) -> None:
    from data_tools import views

    class Job:
        job_id = "abc123"
        action = "build_local_index"
        status = "running"
        exit_code = None
        started_at = "01.01.2026 10:00:00"
        finished_at = ""
        command_text = "python scripts/build_bi_local_index.py"
        output = "Zeile 1"
        status_label = "läuft"

    monkeypatch.setattr(views.service_jobs, "get_service_job", lambda _job_id: Job())

    response = client.get("/daten/jobs/abc123/")
    soup = BeautifulSoup(response.content.decode("utf-8"), "html.parser")

    assert response.status_code == 200
    assert soup.select_one("[data-service-job-id]")["data-service-job-id"] == "abc123"
    assert soup.select_one("#job-status").get_text(strip=True) == "läuft"
    assert soup.select_one("#job-output").get_text(strip=True) == "Zeile 1"
    assert soup.select_one("#job-running-banner") is not None
    assert soup.select_one("#job-completion-message").has_attr("hidden")
    assert soup.select_one('script[src="/static/core/js/service_job_detail.js"]') is not None


def test_old_analysis_service_urls_redirect_to_data_area(client) -> None:
    response = client.get("/analyse/service/")

    assert response.status_code == 302
    assert response.headers["Location"] == "/daten/"


def test_legacy_v1_analysis_output_page_loads(client, monkeypatch, tmp_path) -> None:
    import json

    from analysis import services

    outputs = tmp_path / "analysis_outputs"
    outputs.mkdir()
    (outputs / "job_4.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "job_id": 4,
                "ki_response": "Antwort",
                "markdown": "# Analyse",
                "prompt_text": "Bitte analysieren",
                "status": "done",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(services, "ANALYSIS_OUTPUTS_DIR", outputs)
    monkeypatch.setattr(services, "ANALYSIS_WORKFLOW_DB", tmp_path / "missing_workflow.sqlite")
    monkeypatch.setattr(services, "LOCAL_INDEX_DB", tmp_path / "missing_local.sqlite")

    response = client.get("/analyse/jobs/4/")
    content = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Antwort" in content


def test_analysis_job_detail_renders_result_sections(client, monkeypatch) -> None:
    from analysis import views

    monkeypatch.setattr(
        views.services,
        "get_analysis_output",
        lambda _job_id: {
            "job_id": "workflow:7",
            "session_id": "7123",
            "purpose": "content_analysis",
            "status": "done",
            "schema_version": "2.0",
            "output_type": "raw_analysis",
            "model_name": "none",
            "prompt_version": "web",
            "markdown": "# Analyse",
            "ki_response": "KI-Antwort",
            "prompt_text": "Prompt aus Datei",
            "structured_outputs": [{"output_type": "raw_analysis"}],
            "sources": ["data/analysis_outputs/job_7.raw.json"],
            "has_content": True,
            "error_message": "",
            "ki_response_in_markdown": False,
        },
    )

    response = client.get("/analyse/jobs/workflow:7/")
    soup = BeautifulSoup(response.content.decode("utf-8"), "html.parser")
    headings = [heading.get_text(strip=True) for heading in soup.select("h2")]

    assert response.status_code == 200
    assert "Metadaten" in headings
    assert "KI-Analyse" in headings
    assert "Markdown-Vorschau" in headings
    assert soup.find("summary", string="Verwendeter Prompt") is not None
    assert "Strukturierte Daten" in headings
    assert "Quellen" in headings
    assert "data/analysis_outputs/job_7.raw.json" in soup.get_text()


def test_analysis_job_detail_renders_safe_markdown_preview(client, monkeypatch) -> None:
    from analysis import views

    monkeypatch.setattr(
        views.services,
        "get_analysis_output",
        lambda _job_id: {
            "job_id": "workflow:1",
            "display_job_id": "1",
            "session_id": "8188",
            "status": "done",
            "markdown": "# Überschrift\n\n**Text** <script>alert(1)</script> [Böse](javascript:alert(1))",
            "sources": [],
            "structured_outputs": [],
            "has_content": True,
        },
    )

    content = client.get("/analyse/jobs/workflow:1/").content.decode("utf-8")
    soup = BeautifulSoup(content, "html.parser")
    preview = str(soup.select_one(".markdown-preview"))

    assert '<div class="markdown-preview"><h1>Überschrift</h1>' in content
    assert "<strong>Text</strong>" in content
    assert "<script>" not in content
    assert "javascript:" not in preview
    assert "Markdown-Quelltext anzeigen" in content


def test_prepared_job_detail_offers_in_place_execution(client, monkeypatch) -> None:
    from analysis import views

    job = {
        "job_id": "1",
        "display_job_id": "1",
        "title": "Analyse Sitzung 2026-08-13 - Ortsrat Melle-Mitte",
        "session_id": "8188",
        "status": "prepared",
        "display_status": "Analysegrundlage erstellt",
        "model_name": "none",
        "markdown": "# Grundlage\n\n## KI-Analyse\n",
        "sources": [],
        "structured_outputs": [],
        "has_content": True,
    }
    monkeypatch.setattr(views.services, "get_analysis_output", lambda _job_id: job)

    content = client.get("/analyse/jobs/1/").content.decode("utf-8")

    assert "Job 1" in content
    assert "Analyse Sitzung 2026-08-13 - Ortsrat Melle-Mitte" in content
    assert "Analyse jetzt absenden" in content
    assert 'name="provider_id"' in content
    assert 'name="model_name" value=""' in content
    assert 'id="analysis-job-run-submit"' in content
    assert 'id="analysis-job-run-status"' in content
    assert 'src="/static/core/js/analysis_job.js"' in content

    job["status"] = "error"
    job["model_name"] = "codex"
    retry_content = client.get("/analyse/jobs/1/").content.decode("utf-8")
    assert "Analyse erneut absenden" in retry_content
    assert 'name="model_name" value=""' in retry_content


def test_completed_job_prioritizes_readable_analysis_in_preview(client, monkeypatch) -> None:
    from analysis import views

    monkeypatch.setattr(
        views.services,
        "get_analysis_output",
        lambda _job_id: {
            "job_id": "1",
            "display_job_id": "1",
            "title": "Analyse Sitzung 2026-08-13 - Ortsrat Melle-Mitte",
            "status": "done",
            "markdown": (
                "# Analysegrundlage\n\nInterne Dokumentliste\n\n"
                "## KI-Analyse\n\n### Kurzfassung\n\nLesbares Ergebnis.\n"
            ),
            "sources": [],
            "structured_outputs": [],
            "has_content": True,
        },
    )

    response = client.get("/analyse/jobs/1/")
    soup = BeautifulSoup(response.content.decode("utf-8"), "html.parser")
    preview = soup.select_one(".markdown-preview")

    assert response.status_code == 200
    assert soup.find("h2", string="KI-Analyse") is not None
    assert "Lesbares Ergebnis." in preview.get_text()
    assert "Interne Dokumentliste" not in preview.get_text()
    assert "Vollständige Markdown-Datei anzeigen" in soup.get_text()


def test_answer_reader_only_lists_jobs_with_readable_answers(client, monkeypatch) -> None:
    from analysis import views

    monkeypatch.setattr(
        views.services,
        "list_analysis_outputs",
        lambda: [
            {
                "job_id": "2",
                "display_job_id": "2",
                "title": "Analyse Sitzung 2026-08-14 - Ausschuss",
                "status": "prepared",
                "markdown": "# Analysegrundlage\n\n## KI-Analyse\n",
            },
            {
                "job_id": "3",
                "display_job_id": "3",
                "title": "Analyse mit nachträglich aufbereiteter Antwort",
                "status": "prepared",
                "response_status": "valid_json",
                "markdown": (
                    "# Analysegrundlage\n\n## KI-Analyse\n\n"
                    "### Kurzfassung\n\nNachträglich lesbar gemacht.\n"
                ),
            },
            {
                "job_id": "1",
                "display_job_id": "1",
                "title": "Analyse Sitzung 2026-08-13 - Ortsrat Melle-Mitte",
                "status": "done",
                "model_name": "gpt-5.6-luna",
                "markdown": (
                    "# Analysegrundlage\n\nInterne Dokumentliste\n\n"
                    "## KI-Analyse\n\n### Kurzfassung\n\nLesbares Ergebnis.\n"
                ),
            },
            {
                "job_id": "4",
                "display_job_id": "4",
                "title": "Ungültige Providerantwort",
                "status": "error",
                "response_status": "invalid_json",
                "error_message": "Die KI-Antwort ist kein valides JSON-Objekt.",
                "markdown": (
                    "# Analysegrundlage\n\n## KI-Analyse\n\n"
                    "Nicht als JSON gelieferte Providerantwort.\n"
                ),
            },
            {
                "job_id": "5",
                "title": "Leere Providerantwort",
                "status": "error",
                "response_status": "empty",
                "markdown": "# Analysegrundlage\n\n## KI-Analyse\n\nTechnischer Platzhalter.\n",
            },
            {
                "job_id": "6",
                "title": "Providerfehler",
                "status": "error",
                "response_status": "error",
                "markdown": "# Analysegrundlage\n\n## KI-Analyse\n\nTechnische Fehlermeldung.\n",
            },
        ],
    )

    response = client.get("/analyse/antworten/?job_id=1")
    soup = BeautifulSoup(response.content.decode("utf-8"), "html.parser")
    preview = soup.select_one(".answer-preview")

    assert response.status_code == 200
    assert soup.find("h1", string="Antworten lesen") is not None
    assert len(soup.select(".answer-list-item")) == 2
    assert "Ortsrat Melle-Mitte" in soup.select_one(".answer-list-item.active").get_text()
    assert "Lesbares Ergebnis." in preview.get_text()
    assert "Interne Dokumentliste" not in preview.get_text()
    assert "Ungültige Providerantwort" not in soup.get_text()
    assert "Leere Providerantwort" not in soup.get_text()
    assert "Providerfehler" not in soup.get_text()
    assert soup.select_one('.answer-document a[href="/analyse/jobs/1/"]') is not None


@pytest.mark.parametrize("suffix", ["suche/", "daten/vektor/"])
def test_ri_placeholders_are_informational_only(client, monkeypatch, suffix):
    from core import service_jobs
    def unexpected(*args, **kwargs):
        pytest.fail("Placeholder must not start jobs")
    monkeypatch.setattr(service_jobs, "start_service_job", unexpected)
    response = client.get("/ratsbereich/" + suffix)
    assert response.status_code == 200
    soup = BeautifulSoup(response.content, "html.parser")
    assert "Funktion noch nicht verfügbar" in soup.get_text()
    assert soup.select_one(".nav-menu-label.active").get_text() == "Ratsbereich"
    assert not soup.select("form")
    assert client.post("/ratsbereich/" + suffix, {"action": "fetch_sessions"}).status_code == 405


def test_ri_unknown_session_has_no_fabricated_detail(client, monkeypatch, tmp_path):
    from core.services import ri_sessions
    monkeypatch.setattr(ri_sessions, "RI_LOCAL_INDEX_DB", tmp_path / "missing-ri.sqlite")
    assert client.get("/ratsbereich/sitzungen/123/").status_code == 404


@pytest.mark.parametrize("prefix,own,foreign", [("buergerinformation", "fetch_sessions", "fetch_landkreis_publications"), ("landkreis", "fetch_landkreis_publications", "fetch_sessions")])
def test_public_source_forms_and_actions_are_separated(client, monkeypatch, prefix, own, foreign):
    from core import service_jobs
    monkeypatch.setattr(service_jobs, "start_service_job", lambda *a, **k: pytest.fail("Unexpected job"))
    response = client.get(f"/{prefix}/daten/fetch/")
    assert response.status_code == 200
    soup = BeautifulSoup(response.content, "html.parser")
    actions = [item["value"] for item in soup.select('input[name="action"]')]
    assert own in actions and foreign not in actions
    assert client.post(f"/{prefix}/daten/fetch/", {"action": foreign}).status_code == 400


@pytest.mark.parametrize("prefix,source", [("buergerinformation", "ratsinfo"), ("landkreis", "landkreis")])
def test_source_search_cannot_switch_source_via_query(client, monkeypatch, prefix, source):
    from search import services
    captured = []
    def search(query, **kwargs):
        captured.append(kwargs["source"])
        return {"results": [], "error": None, "warning": None}
    monkeypatch.setattr(services, "search_semantic_documents", search)
    response = client.get(f"/{prefix}/suche/", {"source": "landkreis" if source == "ratsinfo" else "ratsinfo", "q": "Rat"})
    assert response.status_code == 200
    assert captured == [source]
    assert not BeautifulSoup(response.content, "html.parser").select('select[name="source"]')


@pytest.mark.parametrize("selected", ["Ortsrat Melle-Mitte", "Ortsrat Melle Mitte", "Ortsrat Melle–Mitte"])
def test_session_committee_spelling_variants_share_filter(client, monkeypatch, selected):
    from analysis import views
    sessions = [{"session_id": str(index), "date": "2026-03-11", "committee": name,
                 "meeting_name": f"Termin {index}"}
                for index, name in enumerate(["Ortsrat Melle-Mitte", "Ortsrat Melle Mitte", "Rat"])]
    monkeypatch.setattr(views.services, "list_sessions", lambda: sessions)
    response = client.get("/analyse/sitzungen/", {"committee": selected})
    soup = BeautifulSoup(response.content, "html.parser")
    options = soup.select('select[name="committee"] option')
    assert [option.get("value") for option in options if option.get("value")] == ["Ortsrat Melle-Mitte", "Rat"]
    assert "2 Sitzungen gefunden" in soup.get_text()
    assert soup.select_one('select[name="committee"] option[selected]')["value"] == "Ortsrat Melle-Mitte"
    assert sessions[1]["committee"] == "Ortsrat Melle Mitte"
