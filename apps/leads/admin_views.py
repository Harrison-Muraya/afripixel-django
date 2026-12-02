"""CRM lead management views with the Flask pagination contract."""
import csv
import json
from types import SimpleNamespace
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.db.utils import DatabaseError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from apps.accounts.auth import require_admin
from apps.leads.models import Lead


@require_admin("leads")
def admin_leads(request):
    query = Lead.objects.all()
    status = (request.GET.get("status") or "").strip()
    form_type = (request.GET.get("form_type") or "").strip()
    term = (request.GET.get("q") or "").strip()
    if status:
        query = query.filter(status=status)
    if form_type:
        query = query.filter(form_type=form_type)
    if term:
        query = query.filter(Q(name__icontains=term) | Q(email__icontains=term) | Q(phone__icontains=term) | Q(company__icontains=term))
    query = query.order_by("-created_at")
    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="afripixel-leads-{timezone.now():%Y%m%d-%H%M%S}.csv"'
        writer = csv.writer(response)
        writer.writerow(["id", "created_at", "form_type", "status", "name", "email", "phone", "company", "service", "message", "source_path"])
        for lead in query.iterator():
            writer.writerow([lead.id, lead.created_at.isoformat() if lead.created_at else "", lead.form_type, lead.status, lead.name, lead.email, lead.phone, lead.company, lead.service, lead.message, lead.source_path])
        return response
    try:
        form_types = Lead.objects.order_by().values_list("form_type", flat=True).distinct()
        page_obj = Paginator(query, 25).get_page(request.GET.get("page"))
        pagination = SimpleNamespace(
            page=page_obj.number, pages=page_obj.paginator.num_pages,
            has_prev=page_obj.has_previous(), prev_num=page_obj.previous_page_number() if page_obj.has_previous() else None,
            has_next=page_obj.has_next(), next_num=page_obj.next_page_number() if page_obj.has_next() else None,
        )
        leads = page_obj.object_list
    except DatabaseError:
        form_types, pagination, leads = [], None, []
        messages.error(request, "The legacy leads table is not available. Configure the existing database to use CRM workflows.")
    return render(request, "admin/leads.html", {"leads": leads, "form_types": form_types, "pagination": pagination})


@require_admin("leads")
def admin_lead_detail(request, lead_id):
    lead = get_object_or_404(Lead, id=lead_id)
    if request.method == "POST":
        status = request.POST.get("status", "new")
        if status not in {"new", "contacted", "won", "lost"}:
            status = lead.status
        lead.status = status
        lead.notes = (request.POST.get("notes") or "").strip()
        lead.updated_at = timezone.now()
        lead.save(update_fields=["status", "notes", "updated_at"])
        messages.success(request, "Lead updated.")
        return redirect("admin_lead_detail", lead_id=lead.id)
    try:
        payload = json.loads(lead.payload_json or "{}")
        if not isinstance(payload, dict):
            payload = {}
    except (TypeError, ValueError):
        payload = {}
    return render(request, "admin/lead_detail.html", {"lead": lead, "lead_payload": payload})
