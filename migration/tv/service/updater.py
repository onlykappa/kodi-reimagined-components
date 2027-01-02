"""The TV version's updater, in place of the PC's, which offers the Windows installer. There is nothing to fetch for a TV yet: its updates need releases of their own first."""


def run(check_only=False):
    if check_only:
        return
    import xbmcgui
    from shared import t
    xbmcgui.Dialog().ok(t('Check for updates'), t('The TV version does not update itself yet.'))


def background(xbmc, monitor, wait=90):
    """Nothing to look for."""
