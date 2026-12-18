def roles(request):
    p = getattr(getattr(request, "user", None), "profile", None) if getattr(request, "user", None) and request.user.is_authenticated else None
    return {"role": p.role if p else ("ADMIN" if getattr(request.user, "is_superuser", False) else None), "profile": p}
