#!/usr/bin/env node
// Draws built layers on a dark map: node tools/preview.js out.png lat lon zoom "maps/Crime Zones.kmz" [more.kmz ...]
// Needs playwright and maplibre-gl (npm install --no-save maplibre-gl playwright) and python3 to read the KMZ files.
const { chromium } = require('playwright')
const { execFileSync } = require('child_process')
const path = require('path')

const READ = `
import base64, json, sys, zipfile, xml.etree.ElementTree as ET
k = '{http://www.opengis.net/kml/2.2}'
ring = lambda e: [[float(v) for v in p.split(',')[:2]] for p in e.text.split()]
out, icons = [], {}
for file in sys.argv[1:]:
    with zipfile.ZipFile(file) as z:
        for n in z.namelist():
            if n.endswith('.png'): icons[n[6:-4]] = 'data:image/png;base64,' + base64.b64encode(z.read(n)).decode()
        for m in ET.fromstring(z.read('doc.kml')).iter(k + 'Placemark'):
            rings = [ring(c) for c in m.iter(k + 'coordinates')]
            area = m.find(k + 'Polygon') is not None
            out.append({'type': 'Feature', 'properties': {'icon': m.find(k + 'styleUrl').text[1:]},
                'geometry': {'type': 'Polygon', 'coordinates': rings} if area else {'type': 'Point', 'coordinates': rings[0][0]}})
print(json.dumps({'icons': icons, 'data': {'type': 'FeatureCollection', 'features': out}}))`

async function main([out, lat, lon, zoom, ...files]) {
  const layer = JSON.parse(execFileSync('python3', ['-c', READ, ...files], { maxBuffer: 1e8 }))
  const browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 540, height: 675 }, deviceScaleFactor: 2 })
  await page.setContent('<body style="margin:0"><div id="map" style="height:675px"></div></body>')
  const lib = path.dirname(require.resolve('maplibre-gl'))
  await page.addScriptTag({ path: path.join(lib, 'maplibre-gl.js') })
  await page.addStyleTag({ path: path.join(lib, 'maplibre-gl.css') })
  await page.evaluate(async ({ layer, center, zoom }) => {
    const map = new maplibregl.Map({ container: 'map', style: 'https://tiles.openfreemap.org/styles/dark', center, zoom,
      attributionControl: { compact: false } })
    await new Promise(done => map.once('load', done))
    for (const [name, url] of Object.entries(layer.icons)) map.addImage(name, (await map.loadImage(url)).data, { pixelRatio: 2 })
    map.addSource('layer', { type: 'geojson', data: layer.data })
    const kind = type => ['==', ['geometry-type'], type]
    map.addLayer({ id: 'fill', type: 'fill', source: 'layer', filter: kind('Polygon'), paint: { 'fill-color': '#C61C1C', 'fill-opacity': 0.4 } })
    map.addLayer({ id: 'edge', type: 'line', source: 'layer', filter: kind('Polygon'), paint: { 'line-color': '#E83620', 'line-width': 2.5 } })
    map.addLayer({ id: 'pins', type: 'symbol', source: 'layer', filter: kind('Point'), layout: { 'icon-image': ['get', 'icon'], 'icon-anchor': 'bottom', 'icon-allow-overlap': true } })
    await new Promise(done => map.once('idle', done))
  }, { layer, center: [+lon, +lat], zoom: +zoom })
  await page.screenshot({ path: out })
  await browser.close()
}

main(process.argv.slice(2)).catch(error => { console.error(error); process.exit(1) })
