import re
import sys
import requests
from url_finder import URLFinder

def url_hook(some_str):
    if not isinstance(some_str, str) or not some_str.startswith(("http://", "https://")):
        raise ImportError(f"URL scheme not supported: {some_str}")
    
    try:
        response = requests.get(some_str, timeout=5)
        if response.status_code != 200:
            raise ImportError(f"Server returned status {response.status_code} for URL: {some_str}")
        response.encoding = 'utf-8'
        data = response.text
    except requests.RequestException as e:
        # Обработка исключения для недостижимого хоста
        raise ImportError(f"Host unreachable at {some_str}: {e}") from e
    
    filenames = re.findall(r"[a-zA-Z_][a-zA-Z0-9_]*\.py", data)
    modnames = {name[:-3] for name in filenames}
    
    return URLFinder(some_str, modnames)

# Регистрация хука в sys.path_hooks как при прямом запуске, так и при импорте
if url_hook not in sys.path_hooks:
    sys.path_hooks.append(url_hook)
