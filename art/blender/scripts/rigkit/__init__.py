"""rigkit — 블렌더 밖 순수 파이썬 도우미.

설계: hex_to_linear·line_widths 는 표준 라이브러리만 쓴다(블렌더 내장 파이썬 3.13 에는
Pillow 가 없다). Pillow·numpy 는 그것이 필요한 함수 안에서만 지연 import 하므로
블렌더 안에서 `import rigkit` 해도 깨지지 않는다.
"""
from .core import *  # noqa: F401,F403
from .core import __all__  # noqa: F401
