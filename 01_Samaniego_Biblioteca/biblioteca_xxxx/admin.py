from django.contrib import admin
from .models import *
admin.site.register([m for m in (globals()[n] for n in dir()) if isinstance(m,type) and hasattr(m,'_meta') and m._meta.app_label=='biblioteca_xxxx'])
