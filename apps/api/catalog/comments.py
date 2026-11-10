import json
from datetime import timedelta

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from .models import CreativeWork, WorkComment
from .uploads import user_from_token

MAX_COMMENTS_PER_MINUTE = 5


def _private_json(payload, status=200):
    response = JsonResponse(payload, status=status)
    response["Cache-Control"] = "no-store"
    return response


def _comment_payload(comment, viewer=None):
    profile = getattr(comment.author, "creator_profile", None)
    return {
        "id": comment.id,
        "body": comment.body,
        "createdAt": comment.created_at.isoformat(),
        "author": profile.display_name if profile else comment.author.username,
        "isOwn": bool(viewer and (viewer.pk == comment.author_id or viewer.is_staff)),
    }


def _optional_user(request):
    if not request.headers.get("Authorization"):
        return None
    try:
        return user_from_token(request)
    except PermissionError:
        return None


@csrf_exempt
def work_comments(request, work_id):
    if request.method not in {"GET", "POST"}:
        return JsonResponse({"error": "GET or POST required"}, status=405)
    work = CreativeWork.objects.filter(pk=work_id, published=True).first()
    if not work:
        return JsonResponse({"error": "Work not found"}, status=404)

    if request.method == "GET":
        try:
            page = int(request.GET.get("page", "1"))
        except ValueError:
            page = 1
        page = max(1, min(page, 100000))
        comments = WorkComment.objects.filter(work=work).select_related("author", "author__creator_profile")
        total = comments.count()
        start = (page - 1) * 20
        viewer = _optional_user(request)
        return _private_json({
            "comments": [_comment_payload(comment, viewer) for comment in comments[start:start + 20]],
            "page": page,
            "total": total,
            "hasMore": start + 20 < total,
        })

    try:
        user = user_from_token(request)
    except PermissionError as exc:
        return JsonResponse({"error": str(exc)}, status=401)
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    body = payload.get("body") if isinstance(payload, dict) else None
    if not isinstance(body, str) or not body.strip() or len(body.strip()) > 1000:
        return JsonResponse({"error": "Comment must be 1–1000 characters"}, status=400)
    recent = WorkComment.objects.filter(author=user, created_at__gte=timezone.now() - timedelta(minutes=1)).count()
    if recent >= MAX_COMMENTS_PER_MINUTE:
        return _private_json({"error": "Please wait before posting another comment"}, status=429)
    comment = WorkComment.objects.create(work=work, author=user, body=body.strip())
    comment.author = user
    return _private_json({"comment": _comment_payload(comment, user)}, status=201)


@csrf_exempt
def delete_work_comment(request, work_id, comment_id):
    if request.method != "DELETE":
        return JsonResponse({"error": "DELETE required"}, status=405)
    try:
        user = user_from_token(request)
    except PermissionError as exc:
        return JsonResponse({"error": str(exc)}, status=401)
    comment = WorkComment.objects.filter(pk=comment_id, work_id=work_id, work__published=True).first()
    if not comment:
        return JsonResponse({"error": "Comment not found"}, status=404)
    if comment.author_id != user.pk and not user.is_staff:
        return JsonResponse({"error": "You cannot remove this comment"}, status=403)
    comment.delete()
    return _private_json({"deleted": True})
