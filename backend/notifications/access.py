def visible_notifications(user, queryset):
    if user.is_authenticated and user.is_active:
        return queryset.filter(recipient=user)
    return queryset.none()
