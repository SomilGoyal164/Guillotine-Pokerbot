'''
Upload validation, the same checks the server runs (contracts/queue.md,
Validation checks; contracts/api.yaml, uploadVersion): the upload request's
size and UTF-8 checks, then the static stages. The session stage (100 hands
against a house bot) is run_match with full limits; `./dealer check` and
the worker both run it after these.

    problem = static_check(data)      # None, or a dict with 'category' and details
'''
import ast
import sys

MAX_BYTES = 2097152
ALLOWED_PACKAGES = ('numpy', 'eval7', 'eval52', 'pkbot')


def upload_check(data):
    '''
    What the upload request refuses before validation: size, UTF-8.
    '''
    if not 1 <= len(data) <= MAX_BYTES:
        return {'category': 'size', 'message': f'the file must be 1 byte to {MAX_BYTES} bytes (2 MB)'}
    try:
        data.decode('utf-8')
    except UnicodeDecodeError:
        return {'category': 'not_utf8', 'message': 'the file is not UTF-8 text'}
    return None


def static_check(data, allowed=ALLOWED_PACKAGES):
    '''
    The static stages, in order: compile, then imports. None if both pass.
    '''
    try:
        code = compile(data, '<bot>', 'exec', flags=ast.PyCF_ONLY_AST, dont_inherit=True)
    except SyntaxError as e:
        return {'category': 'syntax_error', 'line': e.lineno, 'col': e.offset, 'message': e.msg}
    except Exception:   # RecursionError, MemoryError, ValueError (null bytes): no message shown
        return {'category': 'compile_error'}
    try:
        compile(code, '<bot>', 'exec', dont_inherit=True)
    except SyntaxError as e:
        # Errors found only when compiling the tree ('return' outside a function, ...).
        return {'category': 'syntax_error', 'line': e.lineno, 'col': e.offset, 'message': e.msg}
    except Exception:
        return {'category': 'compile_error'}
    ok = set(sys.stdlib_module_names) | set(allowed)
    for node in ast.walk(code):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            # A relative import has no file to import from: only one file is uploaded.
            names = ['.' * node.level + (node.module or '')] if node.level else [node.module]
        else:
            continue
        for name in names:
            if name.split('.')[0] not in ok:
                return {'category': 'disallowed_import', 'line': node.lineno, 'module': name}
    return None
