
# --- openorbis-hotfix-shim (v1.0.6 proxy fix): re.sub bad-escape wrapper ---
# The daemon's browser_proxy_handler passes a replacement template containing
# the injected <script data-origin-url="{url}">bridge</script> string to re.sub;
# Python's template parser rejects the bridge's own \x22 escapes ("bad escape \x").
# This wrapper retries with a literal (callable) replacement that still expands
# valid group references. Passthrough on success; guarded so it can never break
# other Python processes.
try:
    import re as _orbis_re

    _orbbis_orig_sub = _orbis_re.sub
    _orbbis_orig_subn = _orbis_re.subn
    _orbis_grp = _orbis_re.compile(r'\\(\d{1,2}|g<[A-Za-z_][A-Za-z0-9_]*>)')

    def _orbis_expand(template):
        parts = []
        idx = 0
        for m in _orbis_grp.finditer(template):
            parts.append(('lit', template[idx:m.start()]))
            parts.append(('grp', m.group(1)))
            idx = m.end()
        parts.append(('lit', template[idx:]))

        def _repl(m):
            out = []
            for kind, val in parts:
                if kind == 'lit':
                    out.append(val)
                else:
                    try:
                        if val.startswith('g<'):
                            out.append(m.group(val[2:-1]) or '')
                        else:
                            out.append(m.group(int(val)) or '')
                    except Exception:
                        out.append('\\' + val)
            return ''.join(out)
        return _repl

    def _orbis_safe_sub(pattern, repl, string, count=0, flags=0):
        try:
            return _orbbis_orig_sub(pattern, repl, string, count, flags)
        except _orbis_re.error:
            if callable(repl):
                raise
            return _orbbis_orig_sub(pattern, _orbis_expand(repl), string, count, flags)

    def _orbis_safe_subn(pattern, repl, string, count=0, flags=0):
        try:
            return _orbbis_orig_subn(pattern, repl, string, count, flags)
        except _orbis_re.error:
            if callable(repl):
                raise
            return _orbbis_orig_subn(pattern, _orbis_expand(repl), string, count, flags)

    _orbis_re.sub = _orbis_safe_sub
    _orbis_re.subn = _orbis_safe_subn
except Exception:
    pass
