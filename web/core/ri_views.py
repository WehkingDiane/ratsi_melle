"""Local UI controls for the RI command-line workflow."""
from pathlib import Path
import sqlite3

from django.http import FileResponse, Http404, HttpResponseBadRequest, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from src.paths import RI_LOCAL_INDEX_DB, RI_ONLINE_INDEX_DB
from . import ri_jobs
from .services import ri_bookmarks, ri_notes, ri_sessions
from .services.session_catalogue import session_list_context
from .ri_forms import ACTIONS

PAGES = {
    "suche": ("Interne Dokumentensuche", "Eine RI-Volltext- oder Vektorsuche ist derzeit nicht vorgesehen."),
    "vektor": ("Suchindex", "Für den Ratsbereich wird derzeit kein Suchindex aufgebaut."),
}
PAGE_ACTIONS = {'zugang': ('ri_login',), 'fetch': ('ri_fetch',), 'build': ('ri_online', 'ri_local')}
TITLES = {'zugang': 'Zugang', 'fetch': 'Unterlagen herunterladen', 'build': 'Datenbank aktualisieren'}


@never_cache
@require_safe
def access_redirect(request):
    """Keep old login bookmarks usable without displaying an authentication page."""
    return redirect('ri:status')


@never_cache
@require_http_methods(['GET', 'HEAD', 'POST'])
def script_page(request, page):
    actions = PAGE_ACTIONS[page]
    action = request.POST.get('action') if request.method == 'POST' else None
    if request.method == 'POST' and action not in actions:
        return HttpResponseBadRequest('Diese Aktion gehört nicht zur gewählten RI-Seite.')
    forms = []
    errors = []
    for key in actions:
        label, _, form_class = ACTIONS[key]
        form = form_class(request.POST if action == key else None, initial={'year': timezone.localdate().year},
                          auto_id=f'id_{key}_%s')
        if action == key and form.is_valid():
            try:
                job_id = ri_jobs.start_job(key, request.POST)
            except ri_jobs.RiJobBusyError as error:
                return redirect(reverse('ri:job', kwargs={'job_id': error.job_id}) + '?already_running=1')
            except (ri_jobs.RiJobError, ValueError) as error:
                errors.append(str(error))
            else:
                return redirect('ri:job', job_id=job_id)
        forms.append({'action': key, 'label': label, 'form': form})
    return render(request, 'core/ri/scripts.html', {
        'active_nav': 'ri', 'title': TITLES[page], 'forms': forms, 'errors': errors,
        'access_page': page == 'zugang', 'active_job': _active_job(),
        'online': _database_status(RI_ONLINE_INDEX_DB), 'local': _database_status(RI_LOCAL_INDEX_DB),
    })


def _database_status(path):
    if not Path(path).is_file():
        return {'state': 'noch nicht aufgebaut', 'sessions': None, 'agenda_items': None, 'documents': None}
    try:
        with sqlite3.connect(f'{Path(path).resolve().as_uri()}?mode=ro', uri=True) as connection:
            values = {table: connection.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0]
                      for table in ('sessions', 'agenda_items', 'documents')}
        return {'state': 'vorhanden', **values}
    except sqlite3.Error:
        return {'state': 'nicht lesbar; Datenbank prüfen', 'sessions': None, 'agenda_items': None, 'documents': None}


@never_cache
@require_safe
def status(request):
    errors = []
    try:
        jobs = ri_jobs.list_jobs()
    except (OSError, sqlite3.Error):
        jobs = []
        errors.append('RI-Jobablage ist nicht lesbar.')
    return render(request, 'core/ri/status.html', {
        'active_nav': 'ri', 'title': 'Datenstatus und Jobs', 'jobs': jobs, 'errors': errors,
        'online': _database_status(RI_ONLINE_INDEX_DB), 'local': _database_status(RI_LOCAL_INDEX_DB),
    })


@never_cache
@require_safe
def job_detail(request, job_id):
    job = ri_jobs.get_job(job_id)
    if job is None:
        raise Http404
    return render(request, 'core/ri/job.html', {'active_nav': 'ri', 'title': job['label'], 'job': job,
                                                           'already_running': request.GET.get('already_running') == '1'})


@never_cache
@require_safe
def job_status(request, job_id):
    job = ri_jobs.get_job(job_id)
    if job is None:
        raise Http404
    return JsonResponse({'job': job})


def _active_job():
    try:
        return next((job for job in ri_jobs.list_jobs() if job['running']), None)
    except (OSError, sqlite3.Error):
        return None


@never_cache
@require_safe
def jobs_status(request):
    """Expose RI lifecycle metadata to the RI area's shared job indicator."""
    try:
        jobs = ri_jobs.list_jobs()
    except (OSError, sqlite3.Error):
        return JsonResponse({'error': 'RI-Status nicht verfügbar.'}, status=503)
    active = []
    for job in jobs:
        if job['running']:
            active.append({key: job[key] for key in ('job_id', 'action', 'label', 'status', 'status_label')})
            active[-1].update(area='ri', detail_url=reverse('ri:job', kwargs={'job_id': job['job_id']}))
    return JsonResponse({'active': active})


@require_safe
def placeholder(request, page):
    """Keep unimplemented catalogue/search pages free of RI data."""
    title, description = PAGES[page]
    return render(request, 'core/ri_placeholder.html', {'active_nav': 'ri', 'title': title, 'description': description})


def _catalogue_context():
    return {
        'active_nav': 'ri', 'ri_area': True, 'area_label': 'Ratsbereich',
        'session_list_route': 'ri:session_list', 'session_detail_route': 'ri:session_detail',
        'document_pdf_route': 'ri:document_pdf',
    }


@never_cache
@require_safe
def session_list(request):
    """Show the local RI catalogue using the shared BI list layout."""
    errors = []
    try:
        sessions = ri_sessions.list_sessions()
    except ri_sessions.RiCatalogueError as error:
        sessions = []
        errors.append(str(error))
    return render(request, 'analysis/session_list.html', {
        **_catalogue_context(), **session_list_context(request, sessions), 'errors': errors,
    })


@never_cache
@require_safe
def session_detail(request, session_id):
    """Show one RI session, its TOP labels and locally available documents."""
    try:
        session = ri_sessions.get_session(session_id)
    except ri_sessions.RiCatalogueError:
        return render(request, 'core/ri/catalogue_error.html', _catalogue_context(), status=503)
    if session is None:
        raise Http404('RI-Sitzung nicht gefunden.')
    ri_notes.attach_keys(session)
    try:
        notes = ri_notes.read_notes(session_id)
    except (OSError, sqlite3.Error):
        notes = None
    try:
        bookmarks = ri_bookmarks.read_bookmarks(session_id)
    except (OSError, sqlite3.Error):
        bookmarks = None
    for target in [session, *session['agenda_items']]:
        key = target.get('note_key')
        target['note_body'] = (notes or {}).get(key, '')
        target['bookmark_color'] = (bookmarks or {}).get(key, '')
        target['bookmark_label'] = ri_bookmarks.COLORS.get(target['bookmark_color'], 'keine Markierung')
    return render(request, 'analysis/session_detail.html', {
        **_catalogue_context(), 'session': session, 'session_id': session_id, 'notes_available': notes is not None,
        'bookmarks_available': bookmarks is not None, 'bookmark_colors': ri_bookmarks.COLORS,
    })


def _session_has_personal_target(session_id, key):
    session = ri_sessions.get_session(session_id)
    if session is None:
        raise Http404
    ri_notes.attach_keys(session)
    return key == session['note_key'] or any(item.get('note_key') == key for item in session['agenda_items'])


@never_cache
@require_http_methods(['POST'])
def save_note(request, session_id):
    """Save an inline editor only for a target in the requested RI session."""
    key = request.POST.get('target')
    body = request.POST.get('body')
    original = request.POST.get('original')
    if not key or body is None or original is None:
        return HttpResponseBadRequest()
    body = body.replace('\r\n', '\n')
    original = original.replace('\r\n', '\n')
    try:
        if not _session_has_personal_target(session_id, key):
            return JsonResponse({'error': 'Dieser TOP ist in der Sitzung nicht mehr eindeutig zugeordnet.'}, status=409)
        saved = ri_notes.save_note(session_id, key, body if body.strip() else '', original)
    except (OSError, sqlite3.Error, ri_sessions.RiCatalogueError):
        return JsonResponse({'error': 'Speichern derzeit nicht möglich. Bitte erneut versuchen.'}, status=503)
    if not saved:
        return JsonResponse({'error': 'Die Notiz wurde inzwischen geändert. Bitte Entwurf kopieren und Seite neu laden.'}, status=409)
    return JsonResponse({'saved': True})


@never_cache
@require_http_methods(['POST'])
def save_bookmark(request, session_id):
    """Change the color of a bookmark belonging to the requested RI session."""
    key = request.POST.get('target')
    color = request.POST.get('color')
    if not key or (color != '' and color not in ri_bookmarks.COLORS):
        return JsonResponse({'error': 'Ungültiges Lesezeichen.'}, status=400)
    try:
        if not _session_has_personal_target(session_id, key):
            return JsonResponse({'error': 'Dieser TOP ist in der Sitzung nicht mehr eindeutig zugeordnet.'}, status=409)
        ri_bookmarks.save_bookmark(session_id, key, color)
    except (OSError, sqlite3.Error, ri_sessions.RiCatalogueError):
        return JsonResponse({'error': 'Das Lesezeichen konnte nicht gespeichert werden. Bitte erneut versuchen.'},
                            status=503)
    return JsonResponse({'color': color})


@never_cache
@require_safe
def document_pdf(request, session_id, document_id):
    """Deliver a PDF belonging to this RI session without allowing caching."""
    try:
        path = ri_sessions.get_local_pdf_document(session_id, document_id)
    except ri_sessions.RiCatalogueError:
        return render(request, 'core/ri/catalogue_error.html', _catalogue_context(), status=503)
    if path is None:
        raise Http404('RI-PDF nicht gefunden.')
    try:
        document = path.open('rb')
    except OSError:
        raise Http404('RI-PDF nicht gefunden.') from None
    return FileResponse(document, content_type='application/pdf', filename=path.name)
