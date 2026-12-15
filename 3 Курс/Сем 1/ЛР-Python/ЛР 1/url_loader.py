import requests

class URLLoader:
    def create_module(self, target):
        return None
    
    def exec_module(self, module):
        url = module.__spec__.origin
        try:
            response = requests.get(url, timeout=10)
            if response.status_code != 200:
                raise ImportError(f"Could not load module from {url}, HTTP status {response.status_code}")
            response.encoding = 'utf-8'
            source = response.text
        except requests.RequestException as e:
            raise ImportError(f"Failed to fetch module source from {url}: {e}")
            
        code = compile(source, url, mode="exec")
        exec(code, module.__dict__)
