from django.conf import settings
#import settings
import sys
sys.path.append('../../../common')


def dev(request):
    """dev.

    Args:
        request:
    """
    return {'WEB_DOMAIN': settings.WEB_DOMAIN}


def cfg_assets_root(request):
    return {'ASSETS_ROOT': settings.ASSETS_ROOT}


def global_vars(request):
    if settings.DEV_DOCS:
        docroot = "https://lasair-lsst.readthedocs.io/en/develop"
    else:
        docroot = "https://lasair-lsst.readthedocs.io/en/main"

    # 2026-11-30 KWS/Claude Get the state of the ALADIN_NO_CDS value (or return False).
    return {'docroot': docroot, 'lasair_grafana_url': settings.LASAIR_GRAFANA_URL,
            'ALADIN_NO_CDS': getattr(settings, 'ALADIN_NO_CDS', False)}
