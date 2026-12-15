"""연구 분야 일러스트 (research.yml 의 icon 이름). 선 그림 SVG, 색은 CSS에서 지정."""

_W = '<path class="wl" d="M0 58 Q15 50 30 58 T60 58 T90 58 T120 58"/>'          # 수면
_W2 = '<path class="wl2" d="M0 66 Q15 60 30 66 T60 66 T90 66 T120 66"/>'

ICONS = {
    "waves": _W + _W2 + '<path class="wl2" d="M0 74 Q15 69 30 74 T60 74 T90 74 T120 74"/>'
             '<path d="M8 20 h104 M8 20 v60 M112 20 v60" class="thin"/>'
             '<path d="M14 30 v20 M14 40 l6 -4 M14 40 l6 4" class="acc"/>'
             '<circle cx="86" cy="36" r="3" class="dot"/><circle cx="96" cy="30" r="2" class="dot"/><circle cx="76" cy="30" r="2" class="dot"/>',
    "buoy": _W + _W2 + '<rect x="50" y="34" width="20" height="30" rx="10" class="fill"/>'
            '<path d="M60 64 v12 M54 76 h12" class="acc"/><path d="M60 34 v-14 M60 20 l8 4 -8 4" class="acc"/>'
            '<path d="M42 44 q-6 -6 0 -12 M78 44 q6 -6 0 -12" class="thin"/>',
    "layers": '<path class="wl" d="M0 30 Q15 24 30 30 T60 30 T90 30 T120 30"/>'
              '<rect x="0" y="52" width="120" height="28" class="band"/>'
              '<path class="wl2" d="M0 52 Q20 44 40 52 T80 52 T120 52"/>'
              '<path class="thin" d="M10 42 h12 M98 66 h12"/><text x="8" y="47" class="lbl">ρ₁</text><text x="96" y="76" class="lbl">ρ₂</text>',
    "turbine": _W + _W2 + '<path d="M60 58 V22" class="acc"/><circle cx="60" cy="22" r="3" class="dot"/>'
               '<path d="M60 22 L60 4 M60 22 L76 31 M60 22 L44 31" class="acc"/>'
               '<rect x="44" y="56" width="32" height="8" rx="2" class="fill"/>'
               '<circle cx="34" cy="62" r="5" class="fill"/><circle cx="86" cy="62" r="5" class="fill"/>'
               '<path d="M48 64 L40 80 M72 64 L80 80" class="thin"/>',
    "submarine": '<path class="wl" d="M0 26 Q15 20 30 26 T60 26 T90 26 T120 26"/>'
                 '<path class="wl2" d="M0 26 Q20 16 40 26 Q50 34 60 26 T120 26"/>'
                 '<ellipse cx="62" cy="56" rx="26" ry="9" class="fill"/>'
                 '<path d="M30 56 h-16 M24 52 l-8 4 8 4" class="acc"/><path d="M90 56 l8 -6 v12 z" class="fill"/>',
    "network": '<g class="thin"><path d="M20 20 L60 40 L100 20 M20 40 L60 40 L100 40 M20 60 L60 40 L100 60 M20 20 L60 60 M20 60 L60 20 M60 20 L100 40 M60 60 L100 40"/></g>'
               '<circle cx="20" cy="20" r="5" class="fill"/><circle cx="20" cy="40" r="5" class="fill"/><circle cx="20" cy="60" r="5" class="fill"/>'
               '<circle cx="60" cy="20" r="5" class="fill"/><circle cx="60" cy="40" r="5" class="fill"/><circle cx="60" cy="60" r="5" class="fill"/>'
               '<circle cx="100" cy="40" r="6" class="dot"/>',
    "optimum": '<path d="M14 14 V72 H110" class="thin"/>'
               '<path d="M22 22 C34 70 50 66 62 62 S92 36 104 20" class="acc"/>'
               '<circle cx="30" cy="42" r="3" class="fill"/><circle cx="40" cy="56" r="3" class="fill"/><circle cx="50" cy="63" r="3" class="fill"/>'
               '<circle cx="60" cy="62.5" r="6" class="dot"/><path d="M60 72 v6" class="thin"/>',
    "breakwater": '<path class="wl" d="M0 40 Q10 34 20 40 T40 40 T60 40"/><path class="wl2" d="M66 46 Q78 44 90 46 T120 46"/>'
                  '<path d="M48 80 L56 34 H66 L74 80 Z" class="fill"/>'
                  '<path d="M0 80 H120" class="thin"/><path d="M10 52 h22 M26 48 l6 4 -6 4" class="acc"/>',
    "structure": _W + '<path d="M44 80 L50 16 H70 L76 80 M47 50 H73 M45 66 H75 M50 16 L73 50 M70 16 L47 50 M47 50 L75 66 M73 50 L45 66" class="thin"/>'
                 '<rect x="40" y="10" width="40" height="8" rx="2" class="fill"/><path d="M0 80 H120" class="acc"/>',
    "net": _W + '<path d="M34 58 Q60 92 86 58" class="acc"/>'
           '<path d="M40 64 L80 64 M46 72 L74 72 M52 78 L68 78 M44 60 L52 80 M60 58 V82 M76 60 L68 80" class="thin"/>'
           '<circle cx="34" cy="58" r="4" class="fill"/><circle cx="86" cy="58" r="4" class="fill"/>',
    "flow": '<path class="wl" d="M0 24 C30 24 40 40 60 40 S90 24 120 24"/><path class="wl2" d="M0 56 C30 56 40 40 60 40 S90 56 120 56"/>'
            '<circle cx="60" cy="40" r="10" class="fill"/>'
            '<path d="M76 40 q8 -8 16 0 q8 8 16 0 M80 48 q6 6 12 0" class="acc"/><path d="M0 40 h40" class="thin"/>',
}


def icon_svg(name: str) -> str:
    body = ICONS.get(name, ICONS["waves"])
    return f'<svg class="topic-ill" viewBox="0 0 120 84" fill="none" aria-hidden="true">{body}</svg>'
