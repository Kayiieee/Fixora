from django import template

register = template.Library()


@register.filter
def get_item(mapping, key):
    return mapping.get(key, 0)


@register.filter
def initials(name):
    return "".join(word[0] for word in name.split()[:2]).upper()
