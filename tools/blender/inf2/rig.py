"""Kostra pěchoty v4: kostra a klipy soldier.glb (Quaternius SWAT, CC0) přestavěné na lidské proporce těla
Universal Base Characters (Quaternius, CC0). Bez Blenderu, jen numpy.

Postup:
  1. Klidové polohy kloubů SWAT se přesunou na polohy kloubů UBC (páteř, krk, hlava, klíční kosti, paže, prsty, kyčle, kolena, kotníky).
     Klidové rotace kostí zůstávají, takže rotace v klipech dál znamenají totéž.
  2. Klipy Idle_Gun, Walk, Run, Run_Shoot, Idle_Gun_Shoot, Death se přepočítají:
     - kosti s animovaným posunem v kořeni (Body, Foot) se posunou tuze (ofset se otáčí s kostí), Shoulder jen o rozdíl klidové polohy,
     - paže: analytické IK na 2 kosti tak, aby zápěstí bylo přesně tam, kde bylo u SWAT (vůči hrudníku) a se stejnou rotací. Zbraň drží pravé
       zápěstí, levá ruka tak zůstane na předpažbí ve všech klipech (delší paže jen víc pokrčí loket; loket míří jako v originále),
     - nohy: IK tak, aby kotník (kost Foot) seděl na chodidle z klipu (chodidla jsou v SWAT řízená IK, kost Foot je dítě Root).
  3. Výstup: seznam uzlů (jména, hierarchie a pořadí kloubů jako soldier.glb), inverse bind matice pro síť v metrech (uzel sítě bez transformace)
     a klipy jako pole klíčů.
Souřadnice: glTF (y nahoru, předek +z, levá strana postavy +x), metry.
"""
import os
import numpy as np
import glb

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
SRC = os.path.join(ROOT, 'assets/models/soldier.glb')
UBC = os.path.join(ROOT, '.cache/inf2dl/ubc/Exports/Godot - UE/Male.glb')
CLIPS = ['Idle_Gun', 'Walk', 'Run', 'Run_Shoot', 'Idle_Gun_Shoot', 'Death']

RIGID = {'Body', 'PT.L', 'PT.R'}
ANKLE = {'Foot.L', 'Foot.R'}   # chodidlo SWAT má počátek v kotníku u země: kotník UBC se na něj posadí (jen svisle o rozdíl výšky kotníku)
MX = np.diag([-1.0, 1.0, 1.0, 1.0])
FING = {'Index': 'index', 'Middle': 'middle', 'Ring': 'ring', 'Pinky': 'pinky'}


def bone_map():
    """Kloub SWAT -> kloub UBC (poloha). Prsty: SWAT X1 = záprstí (od zápěstí), X2..X4 = články (UBC x_01..x_03)."""
    m = {'Hips': 'pelvis', 'Abdomen': 'spine_01', 'Torso': 'spine_02', 'Chest': 'spine_03', 'Neck': 'neck_01', 'Head': 'Head'}
    for S, s in (('L', 'l'), ('R', 'r')):
        m.update({f'Shoulder.{S}': f'clavicle_{s}', f'UpperArm.{S}': f'upperarm_{s}', f'LowerArm.{S}': f'lowerarm_{s}', f'Wrist.{S}': f'hand_{s}',
                  f'UpperLeg.{S}': f'thigh_{s}', f'LowerLeg.{S}': f'calf_{s}', f'Foot.{S}': f'foot_{s}',
                  f'Thumb1.{S}': f'thumb_01_{s}', f'Thumb2.{S}': f'thumb_02_{s}', f'Thumb3.{S}': f'thumb_03_{s}'})
        for F, f in FING.items():
            m[f'{F}2.{S}'] = f'{f}_01_{s}'
            m[f'{F}3.{S}'] = f'{f}_02_{s}'
            m[f'{F}4.{S}'] = f'{f}_03_{s}'
    return m


def weight_map():
    """Kost UBC (váhy sítě) -> kost SWAT."""
    w = {'root': 'Root', 'pelvis': 'Hips', 'spine_01': 'Abdomen', 'spine_02': 'Torso', 'spine_03': 'Chest', 'neck_01': 'Neck', 'Head': 'Head'}
    for S, s in (('L', 'l'), ('R', 'r')):
        w.update({f'clavicle_{s}': f'Shoulder.{S}', f'upperarm_{s}': f'UpperArm.{S}', f'lowerarm_{s}': f'LowerArm.{S}', f'hand_{s}': f'Wrist.{S}',
                  f'thigh_{s}': f'UpperLeg.{S}', f'calf_{s}': f'LowerLeg.{S}', f'foot_{s}': f'Foot.{S}', f'ball_{s}': f'Foot.{S}', f'ball_leaf_{s}': f'Foot.{S}',
                  f'thumb_01_{s}': f'Thumb1.{S}', f'thumb_02_{s}': f'Thumb2.{S}', f'thumb_03_{s}': f'Thumb3.{S}', f'thumb_04_leaf_{s}': f'Thumb3.{S}'})
        for F, f in FING.items():
            w[f'{f}_01_{s}'] = f'{F}2.{S}'
            w[f'{f}_02_{s}'] = f'{F}3.{S}'
            w[f'{f}_03_{s}'] = f'{F}4.{S}'
            w[f'{f}_04_leaf_{s}'] = f'{F}4.{S}'
    return w


def ubc_joints(path=UBC):
    """Světové klidové polohy kloubů UBC (z inverse bind matic; síť UBC nemá transformaci)."""
    js, buf = glb.read(path)
    sk = js['skins'][0]
    ibm = glb.acc(js, buf, sk['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
    names = [js['nodes'][j]['name'] for j in sk['joints']]
    W = np.linalg.inv(ibm)
    return {n: W[i][:3, 3].copy() for i, n in enumerate(names)}, {n: W[i].copy() for i, n in enumerate(names)}


def rot_of(M):
    R = M[:3, :3]
    s = np.linalg.norm(R, axis=0)
    return R / s[None, :], s


def align(a, b):
    """Minimální rotace (3x3), která otočí směr a na směr b."""
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    if c < -0.999999:
        ax = np.cross(a, [1, 0, 0])
        if np.linalg.norm(ax) < 1e-6:
            ax = np.cross(a, [0, 1, 0])
        ax /= np.linalg.norm(ax)
        return 2 * np.outer(ax, ax) - np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


class Rig:
    def __init__(self, src=SRC, ubc=UBC, shift=None):
        self.js, self.buf = glb.read(src)
        js = self.js
        self.nodes = js['nodes'][:81]
        self.N = len(self.nodes)
        self.P = glb.parents(js)[:self.N]
        self.names = [n['name'] for n in self.nodes]
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.joints = js['skins'][0]['joints']
        self.jn = [self.names[j] for j in self.joints]
        self.t0 = [np.array(n.get('translation', (0, 0, 0)), dtype=np.float64) for n in self.nodes]
        self.q0 = [np.array(n.get('rotation', (0, 0, 0, 1)), dtype=np.float64) for n in self.nodes]
        self.s0 = [np.array(n.get('scale', (1, 1, 1)), dtype=np.float64) for n in self.nodes]
        # klidová (bind) póza originálu = T-póza z inverse bind matic; uzel sítě má měřítko 100 a rotaci -90° X
        mesh_node = next(n for n in js['nodes'] if n.get('name') == 'Swat_Legs')
        Mm = glb.node_local(mesh_node)
        ibm = glb.acc(js, self.buf, js['skins'][0]['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
        WB = {j: Mm @ np.linalg.inv(ibm[k]) for k, j in enumerate(self.joints)}
        W0 = [None] * self.N
        for i in range(self.N):
            if i in WB:
                W0[i] = WB[i]
            else:
                L = glb.node_local(self.nodes[i])
                W0[i] = L if self.P[i] < 0 else W0[self.P[i]] @ L
        self.W0 = W0
        self.ubc_pos, _ = ubc_joints(ubc)
        self._new_rest(shift or {})

    # ------------------------------------------------------------ FK
    def fk(self, t, q, s):
        W = [None] * self.N
        for i in range(self.N):
            L = glb.trs(t[i], q[i], s[i])
            W[i] = L if self.P[i] < 0 else W[self.P[i]] @ L
        return W

    def pos(self, W, n):
        return W[self.idx[n]][:3, 3].copy()

    # ------------------------------------------------------------ nová klidová kostra
    def _new_rest(self, shift):
        bm = bone_map()
        U = self.ubc_pos
        target = {}
        for sw, ub in bm.items():
            target[sw] = U[ub].copy()
        for S, s in (('L', 'l'), ('R', 'r')):   # záprstí prstů: kousek od zápěstí směrem k prvnímu článku
            for F, f in FING.items():
                target[f'{F}1.{S}'] = U[f'hand_{s}'] + (U[f'{f}_01_{s}'] - U[f'hand_{s}']) * 0.2
        old = {n: self.pos(self.W0, n) for n in self.names}
        target['Body'] = target['Hips'] - (old['Hips'] - old['Body'])
        for k, v in shift.items():
            target[k] = target[k] + np.asarray(v)
        self.target = target
        t1 = [t.copy() for t in self.t0]
        # po hierarchii v bind póze: světová rotace kloubu zůstává, poloha = cíl; lokální posun = inverze rodiče (nový) × cíl.
        # Uzly bez cíle drží polohu vůči rodiči (v rámci rodiče).
        W = [None] * self.N
        for i in range(self.N):
            n = self.names[i]
            p = self.P[i]
            if p < 0:
                W[i] = self.W0[i].copy()
                continue
            if n in target:
                Wi = self.W0[i].copy()
                Wi[:3, 3] = target[n]
            else:
                Wi = W[p] @ (np.linalg.inv(self.W0[p]) @ self.W0[i])
            W[i] = Wi
            t1[i] = (np.linalg.inv(W[p]) @ Wi)[:3, 3]
        self.t1 = t1
        self.W1 = W
        # klidové posuny uzlů pro výstup: u kostí v kořeni (Body, Foot, PT) klidová hodnota uzlu není délka kosti, ale póza;
        # přepočítá se tuze jako animace (W' = W · W0^-1 · W1), u ostatních je to nová délka kosti
        Wn = [None] * self.N
        for i in range(self.N):
            L = glb.trs(self.t0[i], self.q0[i], self.s0[i])
            Wn[i] = L if self.P[i] < 0 else Wn[self.P[i]] @ L
        self.tn = [x.copy() for x in t1]
        self.ankle_dy = float(target['Foot.L'][1] - self.W0[self.idx['Foot.L']][1, 3])
        for i, n in enumerate(self.names):
            if n in ANKLE:
                self.tn[i] = self.t0[i] + np.linalg.inv(Wn[self.P[i]])[:3, :3] @ np.array([0.0, self.ankle_dy, 0.0])
            if n in RIGID and self.P[i] >= 0:
                L = np.linalg.inv(Wn[self.P[i]]) @ Wn[i] @ np.linalg.inv(self.W0[i]) @ W[i]
                self.tn[i] = L[:3, 3]
        self.ibm = [np.linalg.inv(W[j]) for j in self.joints]
        # zrcadlení levé ruky: rámec levého zápěstí v bind póze = MX · rámec pravého · Mloc
        Rr, _ = rot_of(W[self.idx['Wrist.R']])
        Rl, _ = rot_of(W[self.idx['Wrist.L']])
        m = Rr.T @ MX[:3, :3] @ Rl
        self.Mloc = np.eye(4)
        self.Mloc[:3, :3] = np.round(m)
        self.Mloc_raw = m

    # ------------------------------------------------------------ klipy
    def clip_raw(self, name):
        js, buf = self.js, self.buf
        a = next(a for a in js['animations'] if a['name'].split('|')[-1] == name)
        ch = {}
        times = set()
        for c in a['channels']:
            smp = a['samplers'][c['sampler']]
            t = glb.acc(js, buf, smp['input'])[:, 0]
            v = glb.acc(js, buf, smp['output'])
            node = c['target']['node']
            if node >= self.N:
                continue
            ch[(node, c['target']['path'])] = (t, v)
            times.update(np.round(t, 5).tolist())
        return sorted(times), ch

    def retarget(self, name, arm_ik=True, leg_ik=True, drop=0.02, wpn=None):
        times, ch = self.clip_raw(name)
        out_q = {i: [] for i in range(self.N)}
        out_t = {i: [] for i in range(self.N)}
        tr_nodes = sorted({n for (n, p) in ch if p == 'translation'})
        stat = {'arm_err': 0.0, 'leg_err': 0.0, 'leg_clamp': 0}
        for tm in times:
            t = [x.copy() for x in self.t0]
            q = [x.copy() for x in self.q0]
            s = [x.copy() for x in self.s0]
            for (n, p), (tt, vv) in ch.items():
                v = glb.sample(tt, vv, tm, p)
                if p == 'translation':
                    t[n] = v.copy()
                elif p == 'rotation':
                    q[n] = v / np.linalg.norm(v)
                else:
                    s[n] = v.copy()
            Wo = self.fk(t, q, s)   # originál
            t2 = [x.copy() for x in self.tn]
            for n in tr_nodes:
                nm = self.names[n]
                if nm in ANKLE:
                    t2[n] = t[n] + np.linalg.inv(Wo[self.P[n]])[:3, :3] @ np.array([0.0, self.ankle_dy, 0.0])
                elif nm in RIGID:   # tuhý ofset v rámci kosti: W'(τ) = W(τ) · W0^-1 · W1 (stejná klidová rotace)
                    D = np.linalg.inv(self.W0[n]) @ self.W1[n]
                    Wp = Wo[self.P[n]]
                    L = np.linalg.inv(Wp) @ Wo[n] @ D
                    t2[n] = L[:3, 3]
                    if nm == 'Body' and drop:   # pánev o kousek níž (kotník UBC je výš a víc vzadu než chodidlo SWAT): nohy se v chůzi nenatahují na doraz
                        t2[n] = t2[n] + np.linalg.inv(Wp)[:3, :3] @ np.array([0.0, -drop, 0.0])
                else:
                    t2[n] = t[n] + (self.t1[n] - self.t0[n])
            W = self.fk(t2, q, s)
            if arm_ik:
                dC = self.pos(W, 'Chest') - self.pos(Wo, 'Chest')
                targets = {}
                mode = wpn['poses'].get(name) if wpn else None
                tw = wpn[mode].get('twist', 0.0) if mode else 0.0
                if tw:   # postoj se zbraní: hrudník natočený (levé rameno dopředu), krk a hlava zpět na cíl
                    Ryw = glb.qmat([0, np.sin(np.radians(tw) / 2), 0, np.cos(np.radians(tw) / 2)])
                    self._rotate_world(q, W, self.idx['Torso'], Ryw)
                    W = self.fk(t2, q, s)
                    self._rotate_world(q, W, self.idx['Neck'], Ryw.T)
                    W = self.fk(t2, q, s)
                Ww = self.weapon_frame(wpn, name, W, Wo, tm, times) if mode else None
                if Ww is not None:   # obě ruce na zbrani: pravá na pistolové rukojeti, levá na předpažbí
                    targets['R'] = Ww @ np.linalg.inv(wpn['A'])
                    targets['L'] = Ww @ glb.trs(wpn['fore']) @ MX @ np.linalg.inv(wpn['A_L']) @ self.Mloc
                for S in ('R', 'L'):
                    pole = self.pos(Wo, f'LowerArm.{S}') - self.pos(Wo, f'UpperArm.{S}')
                    if S in targets:
                        T = targets[S][:3, 3]
                        Rt = targets[S][:3, :3]
                        pole = wpn.get('pole_' + S, pole) if Ww is not None else pole
                        pole = np.asarray(pole, dtype=np.float64)
                    else:   # zápěstí vůči hrudníku jako v originále
                        T = self.pos(Wo, f'Wrist.{S}') + dC
                        Rt, _ = rot_of(Wo[self.idx[f'Wrist.{S}']])
                    axis0 = None
                    W, e, _ = self._ik(t2, q, s, W, f'UpperArm.{S}', f'LowerArm.{S}', f'Wrist.{S}', T, pole, axis0, Rt, pvb=(0, 0, -1), twist_mix=0.5)
                    stat['arm_err'] = max(stat['arm_err'], e)
            if leg_ik:
                for S in ('L', 'R'):
                    T = self.pos(W, f'Foot.{S}')
                    pole = self.pos(Wo, f'LowerLeg.{S}') - self.pos(Wo, f'UpperLeg.{S}')
                    ax = self.pos(Wo, f'Foot.{S}') - self.pos(Wo, f'UpperLeg.{S}')
                    ax /= np.linalg.norm(ax)
                    pole = pole - ax * np.dot(pole, ax)
                    Rr, _ = rot_of(W[self.idx['Root']])
                    Rr1, _ = rot_of(self.W1[self.idx['Root']])
                    fw = (Rr @ Rr1.T) @ np.array([0.0, 0.0, 1.0])
                    pole = pole * 0.3 + fw * 0.08   # koleno vždy spíš dopředu (téměř natažená noha dává neurčitý směr)
                    axis0 = self.pos(Wo, f'Foot.{S}') - self.pos(Wo, f'UpperLeg.{S}')
                    W, e, cl = self._ik(t2, q, s, W, f'UpperLeg.{S}', f'LowerLeg.{S}', f'Foot.{S}', T, pole, axis0, None, end_child=False)
                    stat['leg_err'] = max(stat['leg_err'], e)
                    stat['leg_clamp'] += cl
            for i in range(self.N):
                out_q[i].append(q[i].copy())
                out_t[i].append(t2[i].copy())
        return np.array(times), out_q, out_t, tr_nodes, stat

    def weapon_frame(self, wpn, clip, W, Wo, tm, times):
        """Světová matice zbraně (bez měřítka; počátek = pistolová rukojeť, +z = ústí, +y = nahoru) podle pózy klipu, nebo None (ruce volně).
        Póza 'ready': pažba u pravého ramene níž, ústí šikmo dolů a mírně dovnitř; 'shoot': pažba v rameni, ústí vodorovně dopředu
        (zpětný ráz podle pohybu pravé ruky v originálním klipu)."""
        mode = wpn['poses'].get(clip)
        if not mode:
            return None
        P = wpn[mode]
        sh = self.pos(W, 'UpperArm.R')
        yaw, pitch = np.radians(P['yaw']), np.radians(P['pitch'])
        kick = 0.0
        if mode == 'shoot' and 'kick' in wpn:
            kick = wpn['kick'](clip, tm)
        pitch -= np.radians(P.get('kick_deg', 5.0)) * kick
        Ry = np.array([[np.cos(yaw), 0, np.sin(yaw)], [0, 1, 0], [-np.sin(yaw), 0, np.cos(yaw)]])
        Rx = np.array([[1, 0, 0], [0, np.cos(pitch), -np.sin(pitch)], [0, np.sin(pitch), np.cos(pitch)]])
        Rz = np.eye(3)
        if P.get('roll'):
            r = np.radians(P['roll'])
            Rz = np.array([[np.cos(r), -np.sin(r), 0], [np.sin(r), np.cos(r), 0], [0, 0, 1]])
        R = Ry @ Rx @ Rz
        anchor = sh + np.array(P['anchor'], dtype=np.float64) + np.array([0, 0, -0.035]) * kick
        M = np.eye(4)
        M[:3, :3] = R
        M[:3, 3] = anchor - R @ np.asarray(wpn['butt'], dtype=np.float64)
        return M

    def _ik(self, t, q, s, W, a, b, c, T, pole, axis0, Rt, end_child=True, pvb=(0, 0, 1), twist_mix=0.0):
        """2 kosti: a (kořen), b (kloub), c (konec). end_child=False: c není dítě b (chodidlo), jeho délka = klidová vzdálenost b–c.
        Upraví q[a], q[b] (a q[c], když Rt) na místě, vrátí nové W, chybu polohy konce a příznak natažení."""
        ia, ib, ic = self.idx[a], self.idx[b], self.idx[c]
        L1 = np.linalg.norm(self.W1[ib][:3, 3] - self.W1[ia][:3, 3])
        L2 = np.linalg.norm(self.W1[ic][:3, 3] - self.W1[ib][:3, 3])
        S0 = W[ia][:3, 3]
        d = T - S0
        dl = np.linalg.norm(d)
        u = d / max(dl, 1e-9)
        clamp = 0
        dmax = (L1 + L2) * 0.9995
        dmin = abs(L1 - L2) + 1e-4
        if dl > dmax:
            dl = dmax
            clamp = 1
        dl = max(dl, dmin)
        x = (L1 * L1 - L2 * L2 + dl * dl) / (2 * dl)
        h = np.sqrt(max(L1 * L1 - x * x, 0.0))
        pv = pole - u * np.dot(pole, u)
        if np.linalg.norm(pv) < 1e-6:
            pv = np.cross(u, [1, 0, 0])
        pv /= np.linalg.norm(pv)
        E = S0 + u * x + pv * h
        Tq = S0 + u * dl
        # kosti se nastaví úplně (směr i natočení kolem osy): strana kloubu 'pvb' (v bind póze) míří na pv
        # (koleno dopředu na pól, loket dozadu od ohybu); u druhé kosti se natočení smíchá s natočením konce (Rt), aby se zápěstí nekroutilo
        ic_dir = self.W1[ic][:3, 3] - self.W1[ib][:3, 3]
        self._set_bone(q, W, ia, self.W1[ib][:3, 3] - self.W1[ia][:3, 3], pvb, E - S0, pv)
        W = self.fk(t, q, s)
        d2 = Tq - W[ib][:3, 3]
        f2 = pv - d2 * np.dot(pv, d2) / np.dot(d2, d2)
        if Rt is not None and twist_mix > 0:
            Rc1, _ = rot_of(self.W1[ic])
            fe = Rt @ (Rc1.T @ np.asarray(pvb, dtype=np.float64))   # strana pvb podle cílové rotace konce
            fe = fe - d2 * np.dot(fe, d2) / np.dot(d2, d2)
            if np.linalg.norm(fe) > 1e-6 and np.linalg.norm(f2) > 1e-6:
                f2 = f2 / np.linalg.norm(f2) * (1 - twist_mix) + fe / np.linalg.norm(fe) * twist_mix
        self._set_bone(q, W, ib, ic_dir, pvb, d2, f2)
        W = self.fk(t, q, s)
        if Rt is not None:   # světová rotace konce = cílová
            Rp, _ = rot_of(W[self.P[ic]])
            q[ic] = glb.mat2q(Rp.T @ Rt)
            W = self.fk(t, q, s)
        if end_child:
            err = float(np.linalg.norm(W[ic][:3, 3] - T))
        else:
            Rb1, _ = rot_of(self.W1[ib])
            Rb, _ = rot_of(W[ib])
            endp = W[ib][:3, 3] + Rb @ (Rb1.T @ (self.W1[ic][:3, 3] - self.W1[ib][:3, 3]))
            err = float(np.linalg.norm(endp - T))
        return W, err, clamp

    def _set_bone(self, q, W, i, db, fb, d, f):
        """Světová rotace kosti i taková, že bind směr db -> d a bind strana fb -> f (obojí kolmo)."""
        def basis(a, b):
            a = np.asarray(a, dtype=np.float64)
            a = a / np.linalg.norm(a)
            b = np.asarray(b, dtype=np.float64) - a * np.dot(b, a)
            if np.linalg.norm(b) < 1e-9:
                b = np.cross(a, [1, 0, 0]) if abs(a[0]) < 0.9 else np.cross(a, [0, 1, 0])
            b = b / np.linalg.norm(b)
            return np.stack([a, b, np.cross(a, b)], 1)
        Rb1, _ = rot_of(self.W1[i])
        Rw = basis(d, f) @ basis(db, fb).T @ Rb1
        Rp, _ = rot_of(W[self.P[i]])
        q[i] = glb.mat2q(Rp.T @ Rw)

    def _rotate_world(self, q, W, i, Rw):
        """Přidá světovou rotaci Rw ke kosti i (přepočet na lokální kvaternion)."""
        Ri, _ = rot_of(W[i])
        Rp, _ = rot_of(W[self.P[i]])
        q[i] = glb.mat2q(Rp.T @ (Rw @ Ri))


if __name__ == '__main__':
    r = Rig()
    for n in ('Hips', 'Chest', 'Head', 'UpperArm.R', 'LowerArm.R', 'Wrist.R', 'UpperLeg.L', 'LowerLeg.L', 'Foot.L', 'Index2.R', 'Thumb1.R'):
        print(f'{n:11s} old {np.round(r.pos(r.W0, n), 3)}  new {np.round(r.pos(r.W1, n), 3)}')
    for c in CLIPS:
        tm, oq, ot, trn, st = r.retarget(c)
        print(c, len(tm), 'keys', st)
