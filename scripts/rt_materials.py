"""Write src/compat/rt/data/textures.json: what the path tracing renderer (ref_rt) must know about Gunman's textures.

    python -I scripts/rt_materials.py

Only names and numbers, no game art. The names are those in the maps, in lower case; RayTracedGL1 reads the file from rt/data.
"""
import json, os

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src', 'compat', 'rt', 'data', 'textures.json')
items = []
def add(names, **what):
    for n in names.split():
        items.append({'textureName': n, **what})

# Water: the colour that is left of white light after one metre, and how dense it is. Without this it is all the same clear water.
add('!w_blue1', isWater=True, waterColor=[100, 165, 235], waterDensity=1.0)
add('!w_blue2', isWater=True, waterColor=[60, 120, 190], waterDensity=1.5)
add('!w_dark1', isWater=True, waterColor=[165, 155, 95], waterDensity=2.0)
add('!w_muck1', isWater=True, waterColor=[170, 165, 120], waterDensity=2.5)
add('!swampd', isWater=True, waterColor=[150, 135, 95], waterDensity=3.0)
add('!labwatr', isWater=True, waterColor=[190, 160, 170], waterDensity=1.5)

# Lava is not water: it cannot be seen through and gives off light.
add('!w_lava1 !w_lava2', forceOpaque=True, emissiveMult=0.3)
add(' '.join('+%dlava' % i for i in range(8)), emissiveMult=0.5)

# Lamps. The light entities of the maps do most of the lighting; this makes the panels themselves bright.
add('lightblu lightred lightre2 lightwht lightyel {lightmp {lightrd', emissiveMult=0.7)
add('biglight light2 light3 reblite1 reblite2 reblite3 reblite4 reblite6 reblite7 reblite9 rustlit2 rustlite litgrdaq', emissiveMult=0.4)
add('liteaqua litechaq litgrdrd litrmaqu litedisk reblite8 lighthex', emissiveMult=0.4)

# Gunman's list of glowing textures for the light compiler is lost, but its lightmaps show them: every face of these is at full
# brightness in one colour, wherever it is. Names from all maps, 2026-12-26.
add('listrprd listrpgn listrpbl solidred rebxtra1 rebxtra2 rebxraz0 halcube3 halblank', emissiveMult=0.7)
add(' '.join('rebxray%d' % i for i in range(10)), emissiveMult=0.7)
add('+0static +1static +2static +3static +0grnstc +1grnstc +2grnstc +3grnstc', emissiveMult=0.4)

# Glass, where the map makes it see-through.
add('glas_grn glasdark glassred rebglas1 rebglas2 rebglas3 rustglas', isGlassIfTranslucent=True, roughnessDefault=0.0)

names = [i['textureName'] for i in items]
assert len(names) == len(set(names))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w', encoding='ascii', newline='\n') as f:
    f.write('{\n  "version": 0,\n  "array": [\n' + ',\n'.join('    ' + json.dumps(i) for i in items) + '\n  ]\n}\n')
print('%d textures in %s' % (len(items), OUT))
