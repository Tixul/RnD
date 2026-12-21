"""RAM : rien ne se chevauche (carte du lien)"""
import re
t = open('build/verre.map', errors='replace').read()
g = lambda s: sum(int(m, 16) for m in re.findall(r'\s[0-9A-F]+\s+([0-9A-F]+) ' + s + r'\s+\(main\.rel\)', t))
s = {n: int(a, 16) for n, a in re.findall(r'(_m7_draw|_m7_end|_repere_end|_repere)\s+([0-9A-F]+) f_code', t)}
z = [('variables', 0x4000, g('f_area')), ('f_ramc', 0x4100, g('f_ramc')), ('m7', 0x5480, s['_m7_end'] - s['_m7_draw']), ('objets', 0x5D00, s['_repere_end'] - s['_repere']), ('fixes', 0x6000, 0x360)]
for (n, a, l), (n2, a2, _) in zip(z, z[1:]): assert l and a + l <= a2, (n, hex(a + l), 'depasse sur', n2)
print('RAM :', ', '.join(f'{n} {a:#x}+{l}' for n, a, l in z))
