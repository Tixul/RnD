"""RAM : rien ne se chevauche"""
import re
t = open('build/heliostat.map', errors='replace').read()
g = lambda s: sum(int(m, 16) for m in re.findall(r'\s[0-9A-F]+\s+([0-9A-F]+) ' + s + r'\s+\(main\.rel\)', t))
s = {n: int(a, 16) for n, a in re.findall(r'(_rz_draw|_rz_end)\s+([0-9A-F]+) f_code', t)}
z = [('variables', 0x4000, g('f_area')), ('f_ramc', 0x4380, g('f_ramc')), ('sprites et files', 0x6500, 0x280), ('rz', 0x6780, s['_rz_end'] - s['_rz_draw']), ('param', 0x6900, 0x30), ('pile (reserve)', 0x6A00, 0x180)]
for (n, a, l), (n2, a2, _) in zip(z, z[1:]): assert l and a + l <= a2, (n, hex(a + l), 'depasse sur', n2)
print('RAM :', ', '.join(f'{n} {a:#x}+{l}' for n, a, l in z))
