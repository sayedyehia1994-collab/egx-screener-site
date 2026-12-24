#!/usr/bin/env python3
"""Write a small, safe failure record for the status page.

Only structured values produced by this repository belong here. Never copy raw provider
responses or unbounded workflow logs into status.json.
"""
import json
import os
import tempfile


def failure_path():
    return os.environ.get('EGX_FAILURE_PATH', '/tmp/egx-run-failure.json')


def record_failure(step, code, summary_ar, details=None, path=None):
    destination = path or failure_path()
    record = {
        'step': str(step),
        'code': str(code),
        'summary_ar': str(summary_ar),
        'details': details or {},
    }
    directory = os.path.dirname(os.path.abspath(destination))
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.run-failure-', suffix='.json', dir=directory)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            json.dump(record, fh, ensure_ascii=False, separators=(',', ':'))
            fh.write('\n')
        os.replace(tmp, destination)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return record
