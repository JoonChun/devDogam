"""인물 모듈 공용 도우미(블렌더 안에서만): 메시 만들기·UV 구·돌림체·튜브·원기둥, 그리고 매니저 공통 얼굴.

정도전(Task 14)에서 옮겼다. 정도전 산출물이 바이트 그대로 나오도록 만드는 순서·이름·값을 바꾸지 않는다.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import scene_common as sc  # noqa: E402


# 국궁 때 두 팔(소매·손, 그리고 앞팔에 달린 소품)이 함께 움직이는 공수 회전(허리 로컬, X 만).
# 두 어깨 피벗이 같은 높이·깊이(±x 만 다름)라 같은 X 회전이면 두 손이 같은 만큼 움직여 소품을 놓지 않는다.
# (Task 18 전에는 앞·뒤 팔에 Z ±12° 를 반대로 줘서 국궁 최저점에서 뒤 손이 앙부일구·서책에서 떨어졌다.)
GONGSU_ROT = (math.radians(-20), 0.0, 0.0)


def register_gongsu(waist, pv_front, pv_back):
    """매니저 공통 국궁 등록: 허리 waist 를 숙이고 두 팔 피벗을 같은 GONGSU_ROT 로 보간(위치는 그대로)."""
    sc.register_bow(waist, [(pv, tuple(pv.location), GONGSU_ROT) for pv in (pv_front, pv_back)])


def mesh(coll, name, verts, faces, hexc, mat_name, smooth=True, marks=()):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    if marks:
        att = me.attributes.new("freestyle_edge", "BOOLEAN", "EDGE")
        want = {tuple(sorted(e)) for e in marks}
        for k, e in enumerate(me.edges):
            if tuple(sorted(e.vertices)) in want:
                att.data[k].value = True
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    me.materials.append(sc.flat(mat_name, hexc))
    for poly in me.polygons:
        poly.use_smooth = (len(poly.vertices) == 4) if smooth == "sides" else bool(smooth)
    return ob


def paint(ob, faces, hexc, mat_name):
    """메시의 일부 면에 두 번째 단색 머티리얼을 칠한다(선 없이 색만 바뀐다 — 재질 경계는 Freestyle 선이 아니다).
    이순신(Task 16)에서 옮겼다."""
    me = ob.data
    me.materials.append(sc.flat(mat_name, hexc))
    k = len(me.materials) - 1
    for f in faces:
        me.polygons[f].material_index = k


def uv_sphere(center, radius, scale=(1, 1, 1), seg=64, rings=32, rot=None):
    """UV 구(극점 정점 1개 — 복제하면 Freestyle 이 테두리로 본다). rot = 3x3 Matrix(스케일 뒤 회전)."""
    verts, faces = [(0.0, 0.0, 1.0)], []
    for i in range(1, rings):
        th = math.pi * i / rings
        for j in range(seg):
            ph = 2 * math.pi * j / seg
            verts.append((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
    verts.append((0.0, 0.0, -1.0))
    south = len(verts) - 1

    def idx(i, j):
        return 0 if i == 0 else south if i == rings else 1 + (i - 1) * seg + j % seg

    for i in range(rings):
        for j in range(seg):
            if i == 0:
                faces.append((0, idx(1, j + 1), idx(1, j)))
            elif i == rings - 1:
                faces.append((idx(i, j), idx(i, j + 1), south))
            else:
                faces.append((idx(i, j), idx(i, j + 1), idx(i + 1, j + 1), idx(i + 1, j)))
    out = []
    for x, y, z in verts:
        v = Vector((radius * scale[0] * x, radius * scale[1] * y, radius * scale[2] * z))
        if rot is not None:
            v = rot @ v
        out.append(Vector(center) + v)
    return out, faces


def lathe(profile, seg=72, ry=1.0, cap_bottom=True, cap_top=True):
    """profile = [(z, r)] 아래→위. 단면 = 타원(x 반지름 r, y 반지름 r*ry). 각도 0 = 앞(-Y).
    반환 verts, faces, ring(i, j) → 정점 번호."""
    verts, faces = [], []
    for z, r in profile:
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append(Vector((r * math.sin(a), -r * ry * math.cos(a), z)))
    n = len(profile)

    def ring(i, j):
        return i * seg + j % seg

    for i in range(n - 1):
        for j in range(seg):
            faces.append((ring(i, j), ring(i, j + 1), ring(i + 1, j + 1), ring(i + 1, j)))
    if cap_bottom:
        faces.append(tuple(ring(0, j) for j in reversed(range(seg))))
    if cap_top:
        faces.append(tuple(ring(n - 1, j) for j in range(seg)))
    return verts, faces, ring


def _catmull(pts, n):
    """Catmull-Rom 곡선 위 n 개 점(끝점 포함)."""
    P = [pts[0] + (pts[0] - pts[1])] + list(pts) + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    segs = len(pts) - 1
    for k in range(n):
        u = k / (n - 1) * segs
        i = min(int(u), segs - 1)
        t = u - i
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t))
    return out


def tube(path, radii, n=24, seg=40, cap_start=True, cap_end=True, round_start=False):
    """path(제어점) 를 따라가는 원 단면 튜브. radii(t) → 반지름, t = 시작점부터의 길이 비율(0..1). 끝은 평면 뚜껑.
    round_start: 시작을 반구로 둥글린다 — path[0] 뒤로 시작 반지름 r0 만큼 늘이고, 처음 r0 구간의 반지름을
    r0·sqrt(1-((r0-d)/r0)²) 로 줄인다. 따로 붙인 캡 구와 달리 튜브와 한 겹의 매끈한 면이라
    이음매의 오목한 꺾임과 그 안쪽 실루엣 선 토막이 생기지 않는다(Task 14 리뷰 2)."""
    ctrl = [Vector(p) for p in path]
    r0 = radii(0.0)
    if round_start:
        ctrl = [ctrl[0] - (ctrl[1] - ctrl[0]).normalized() * r0] + ctrl
    pts = _catmull(ctrl, n)
    dist = [0.0]
    for k in range(1, n):
        dist.append(dist[-1] + (pts[k] - pts[k - 1]).length)
    total = dist[-1]
    lead = dist[min(range(n), key=lambda k: abs(dist[k] - r0))] if round_start else 0.0
    verts, faces = [], []
    prev_n = None
    for k, p in enumerate(pts):
        d = (pts[min(k + 1, n - 1)] - pts[max(k - 1, 0)]).normalized()
        if prev_n is None:
            ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
            nrm = d.cross(ref).normalized()
        else:  # 평행 이동 프레임(비틀림 없음)
            nrm = (prev_n - d * prev_n.dot(d)).normalized()
        prev_n = nrm
        bin_ = d.cross(nrm).normalized()
        if round_start and dist[k] < r0:
            r = r0 * math.sqrt(max(0.0004, 1.0 - ((r0 - dist[k]) / r0) ** 2))
        else:
            r = radii(max(0.0, dist[k] - lead) / max(1e-9, total - lead))
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append(p + (nrm * math.cos(a) + bin_ * math.sin(a)) * r)
    for k in range(n - 1):
        for j in range(seg):
            a, b = k * seg + j, k * seg + (j + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    if cap_start:
        faces.append(tuple(reversed(range(seg))))
    if cap_end:
        faces.append(tuple(range((n - 1) * seg, n * seg)))
    return verts, faces, pts


def cylinder(center, axis, radius, half_len, seg=40):
    axis = Vector(axis).normalized()
    rot = axis.to_track_quat("Z", "Y").to_matrix()
    verts = []
    for z in (-half_len, half_len):
        for j in range(seg):
            a = 2 * math.pi * j / seg
            verts.append(Vector(center) + rot @ Vector((radius * math.cos(a), radius * math.sin(a), z)))
    faces = [(j, (j + 1) % seg, seg + (j + 1) % seg, seg + j) for j in range(seg)]
    faces.append(tuple(reversed(range(seg))))
    faces.append(tuple(range(seg, 2 * seg)))
    return verts, faces


def build_face(head, head_c, head_r, yaw, z, h_px, blush_hex, nose_sign=1.0, brow_lat=(0.035, 0.0)):
    """매니저 공통 얼굴(face_ink: 잉크 Emission 커브·원판, Freestyle 제외, 그룹 head).
    head = 머리 메시(월드 행렬 = 단위, 대기 자세), head_c·head_r = 머리 구, yaw = 머리 회전 3x3(얼굴 방향),
    z = 파츠 z 표. nose_sign = 코 획 기울기 방향(facing left 인물은 -1 로 좌우를 뒤집는다).
    brow_lat = 눈썹 (안쪽 끝, 바깥 끝) 위도(rad). 기본값은 정도전·장영실 그대로. 이순신은 안쪽을 낮춰 결연하게.
    blush_hex = None 이면 볼터치 파츠를 만들지 않는다(이순신: 볼터치 없음). 뜬 세로 타원 눈·감은 눈 ∪·^^ 눈 ∩·거의 수평에 안쪽이 낮은 눈썹·옅은 볼터치·작은 입·벌린 입·코 획."""
    face_coll = sc.face_ink_collection(bpy.context.scene)

    def on_head(lon, lat, lift=1.012):
        dvec = Vector((math.sin(lon) * math.cos(lat), -math.cos(lon) * math.cos(lat), math.sin(lat)))
        dvec = yaw @ dvec
        return head_c + dvec * (head_r * lift), dvec

    def disc(name, lon, lat, rx, ry, hexc, mat_name, seg=32):
        c, n = on_head(lon, lat, 1.006)
        t1 = Vector((0, 0, 1)).cross(n).normalized()
        t2 = n.cross(t1).normalized()
        verts = [tuple(c)] + [tuple(c + t1 * (rx * math.cos(2 * math.pi * j / seg))
                                    + t2 * (ry * math.sin(2 * math.pi * j / seg))) for j in range(seg)]
        faces = [(0, j + 1, (j + 1) % seg + 1) for j in range(seg)]
        ob = mesh(face_coll, name, verts, faces, hexc, mat_name, smooth=False)
        ob.parent = head  # head 의 월드 행렬 = 단위(대기 자세) → 점은 head 로컬 = 월드
        return ob

    def arc(lon0, lon1, lat0, lat1, sag, n=9):
        pts = []
        for k in range(n):
            t = k / (n - 1)
            lat = lat0 + (lat1 - lat0) * t - sag * 4 * t * (1 - t)
            pts.append(on_head(lon0 + (lon1 - lon0) * t, lat, 1.016)[0])
        return pts

    EYE_LON, EYE_LAT = 0.36, -0.20
    for s in (-1, 1):
        lon = s * EYE_LON
        sc.register_part(disc(f"eye_open{s:+d}", lon, EYE_LAT, 0.046, 0.068, sc.INK, "ink"),
                         "eyes_open", "head", z["eyes_open"], role="eyes-open")
        sc.register_part(sc.ink_curve(f"eye_closed{s:+d}", arc(lon - 0.085, lon + 0.085, EYE_LAT - 0.01,
                                                                EYE_LAT - 0.01, 0.022), head, h_px),
                         "eyes_closed", "head", z["eyes_closed"], role="eyes-closed")
        sc.register_part(sc.ink_curve(f"eye_happy{s:+d}", arc(lon - 0.095, lon + 0.095, EYE_LAT - 0.03,
                                                               EYE_LAT - 0.03, -0.05), head, h_px),
                         "eyes_happy", "head", z["eyes_happy"], role="eyes-happy")
        # 눈썹: 거의 수평, 안쪽(코 쪽) 끝이 약간 낮다(결연·차분)
        inner, outer = s * (EYE_LON - 0.15), s * (EYE_LON + 0.13)
        sc.register_part(sc.ink_curve(f"brow{s:+d}", arc(inner, outer, brow_lat[0], brow_lat[1], 0.0, n=5),
                                      head, h_px), "brows", "head", z["brows"])
        if blush_hex is not None:
            sc.register_part(disc(f"blush{s:+d}", s * 0.64, -0.50, 0.085, 0.048, blush_hex, "blush"),
                             "blush", "head", z["blush"])
    sc.register_part(sc.ink_curve("mouth", arc(-0.085, 0.085, -0.63, -0.63, 0.0, n=5), head, h_px),
                     "mouth", "head", z["mouth"], role="mouth")
    sc.register_part(disc("mouth_open", 0.0, -0.63, 0.06, 0.038, sc.INK, "ink"),
                     "mouth_open", "head", z["mouth_open"], role="mouth-open")
    sc.register_part(sc.ink_curve("nose", [on_head(0.035 * nose_sign, -0.37, 1.016)[0],
                                   on_head(-0.01 * nose_sign, -0.46, 1.016)[0]],
                                  head, h_px), "head", "head", z["head"])
