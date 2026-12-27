#!/usr/bin/env python3
"""Build a UK & Ireland emergency-services GeoJSON/CSV dataset from OpenStreetMap."""
import csv, json, os, sys, time, re
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT=os.path.join(ROOT,'data','emergency-services')
os.makedirs(OUT,exist_ok=True)
# Query the actual UK and Ireland country areas rather than a rectangular bbox.
# This avoids accidental inclusion of French sites and keeps the full island coverage.
QUERY='''[out:json][timeout:240];
area["ISO3166-1"~"^(GB|IE)$"]["admin_level"="2"]->.countries;
(
 node["amenity"="fire_station"](area.countries); way["amenity"="fire_station"](area.countries); relation["amenity"="fire_station"](area.countries);
 node["amenity"="police"](area.countries); way["amenity"="police"](area.countries); relation["amenity"="police"](area.countries);
 node["amenity"="ambulance_station"](area.countries); way["amenity"="ambulance_station"](area.countries); relation["amenity"="ambulance_station"](area.countries);
 node["emergency"="ambulance_station"](area.countries); way["emergency"="ambulance_station"](area.countries); relation["emergency"="ambulance_station"](area.countries);
 node["healthcare"="ambulance_station"](area.countries); way["healthcare"="ambulance_station"](area.countries); relation["healthcare"="ambulance_station"](area.countries);
 node["building"="ambulance_station"](area.countries); way["building"="ambulance_station"](area.countries); relation["building"="ambulance_station"](area.countries);
 node["amenity"="hospital"](area.countries); way["amenity"="hospital"](area.countries); relation["amenity"="hospital"](area.countries);
 node["healthcare"="hospital"](area.countries); way["healthcare"="hospital"](area.countries); relation["healthcare"="hospital"](area.countries);
 node["building"="hospital"](area.countries); way["building"="hospital"](area.countries); relation["building"="hospital"](area.countries);
)->.stations;
way(around.stations:250)["highway"]["name"]->.nearby_roads;
(.stations; .nearby_roads;);
out geom;'''
ENDPOINTS=['https://overpass-api.de/api/interpreter','https://overpass.kumi.systems/api/interpreter','https://overpass.private.coffee/api/interpreter']
def fetch():
    body=QUERY.encode()
    last=None
    for attempt in range(3):
        for endpoint in ENDPOINTS:
            try:
                req=Request(endpoint,data=body,headers={'User-Agent':'EmergencyDispatchGameData/1.0 (OpenStreetMap data build)','Content-Type':'application/x-www-form-urlencoded'})
                with urlopen(req,timeout=240) as r: return json.loads(r.read().decode('utf-8'))
            except Exception as e:
                last=e; print(f'Overpass attempt failed: {endpoint}: {e}',file=sys.stderr);time.sleep(3)
    raise RuntimeError(f'All Overpass endpoints failed: {last}')
def classify(t):
    """Keep only primary operational emergency services and explicitly NHS-operated hospitals."""
    a=t.get('amenity'); h=t.get('healthcare'); b=t.get('building'); e=t.get('emergency')
    # Museums and heritage displays are not operational stations, even if mis-tagged.
    name=t.get('name','').casefold()
    ownership=t.get('ownership','').casefold()
    operator_type=t.get('operator:type','').casefold()
    if (t.get('tourism')=='museum' or a=='museum' or t.get('historic')=='museum'
        or t.get('police','').casefold()=='museum' or 'museum' in name):
        return None
    # Only retain sites that are mapped as operational. OSM is community data,
    # so explicitly reject lifecycle/status tags that indicate a closed or future site.
    inactive={'closed','not_operational','not operational','disused','abandoned',
              'demolished','removed','razed','construction','proposed','planned'}
    lifecycle=(t.get('lifecycle','')+' '+t.get('operational_status','')+' '+
               t.get('status','')).casefold().replace('-','_')
    if any(word.replace(' ','_') in lifecycle for word in inactive):
        return None
    inactive_keys=('disused:amenity','abandoned:amenity','proposed:amenity',
                   'construction:amenity','demolished:amenity','removed:amenity',
                   'disused:emergency','abandoned:emergency','proposed:emergency',
                   'disused:fire_station','abandoned:fire_station','closed:amenity',
                   'closed:emergency','closed:fire_station')
    if any(k in t and t.get(k) not in ('no','false','0','') for k in inactive_keys):
        return None
    if t.get('disused') in ('yes','true','1') or t.get('abandoned') in ('yes','true','1'):
        return None
    if t.get('access') == 'private':
        return None
    if a=='fire_station':
        return 'fire'
    if a=='police':
        # Keep actual police stations; exclude public counters and ancillary sites.
        subtype=t.get('police','').casefold().replace('-','_')
        if subtype in {'detention','custody','office','training','storage','range',
                       'checkpoint','community','car_pound','communications',
                       'administrative','forensics','academy','museum','historic'}:
            return None
        if t.get('amenity') in {'prison','detention'} or t.get('building') in {'prison','detention'}:
            return None
        return 'police'
    if a=='ambulance_station' or e=='ambulance_station' or h=='ambulance_station' or b=='ambulance_station':
        # Keep explicitly mapped stations even when the OSM object has no name.
        # Exclude facilities explicitly tagged as privately owned/operated.
        if ownership=='private' or operator_type=='private':
            return None
        return 'ambulance'
    if a=='hospital' or h=='hospital' or b=='hospital':
        operator=(t.get('operator','')+' '+t.get('operator:short','')).casefold()
        ownership=t.get('ownership','').casefold()
        operator_type=t.get('operator:type','').casefold()
        # Be deliberately strict: an unlabelled or privately-operated hospital
        # is not assumed to be NHS. HSE/Irish and independent hospitals are excluded.
        if ownership=='private' or operator_type=='private':
            return None
        if any(term in operator for term in ('nhs','national health service','health and social care')):
            return 'hospital'
    return None
print('Downloading UK and Ireland emergency-services data from OpenStreetMap…')
data=fetch(); features=[]; seen=set(); roads=[]
# Collect named roads within 100 metres of mapped facilities so unnamed
# stations can use the nearest real road rather than an invented label.
for el in data.get('elements',[]):
    tags=el.get('tags',{})
    geom=el.get('geometry') or []
    if tags.get('highway') and tags.get('name') and len(geom)>=2:
        roads.append((tags['name'],[(p['lat'],p['lon']) for p in geom if 'lat' in p and 'lon' in p]))
def nearest_road_name(lat,lon,max_distance=200):
    import math
    best_name=None; best_distance=max_distance+1
    scale=max(0.01,math.cos(math.radians(lat)))
    for road_name,points in roads:
        for (a_lat,a_lon),(b_lat,b_lon) in zip(points,points[1:]):
            ax=(a_lon-lon)*111320*scale; ay=(a_lat-lat)*111320
            bx=(b_lon-lon)*111320*scale; by=(b_lat-lat)*111320
            dx=bx-ax; dy=by-ay; denom=dx*dx+dy*dy
            t=0 if denom==0 else max(0,min(1,-(ax*dx+ay*dy)/denom))
            distance=math.hypot(ax+t*dx,ay+t*dy)
            if distance<best_distance:
                best_distance=distance;best_name=road_name
    return best_name if best_distance<=max_distance else ''
for el in data.get('elements',[]):
    tags=el.get('tags',{}); service=classify(tags)
    if not service: continue
    if el['type']=='node': lat,lon=el.get('lat'),el.get('lon')
    else:
        c=el.get('center') or {}
        geom=el.get('geometry') or []
        if c: lat,lon=c.get('lat'),c.get('lon')
        elif geom:
            lat=sum(p['lat'] for p in geom)/len(geom);lon=sum(p['lon'] for p in geom)/len(geom)
        else: lat=lon=None
    if lat is None or lon is None: continue
    if service=='ambulance' and re.search(r'\bst\.?\s*johns?\b', (tags.get('name','')+' '+tags.get('operator','')), re.I):
        continue
    key=(service,el['type'],el['id'])
    if key in seen: continue
    seen.add(key)
    city=tags.get('addr:city') or tags.get('addr:town') or tags.get('addr:village') or tags.get('addr:hamlet') or tags.get('addr:suburb') or ''
    street=tags.get('addr:street') or tags.get('street') or ''
    original_name=(tags.get('name') or '').strip()
    service_label={'ambulance':'Ambulance','fire':'Fire','police':'Police'}.get(service)
    # Many OSM records have a technically non-empty but useless name such as
    # "Ambulance Station", "Fire Station", "Police Station" or "Ambulance Depot".
    # Treat these as unnamed so the public-facing list gets a useful location.
    generic_names={
        'ambulance': {'ambulance','ambulance station','ambulance depot','ambulance centre',
                      'ambulance center','ambulance base','a&e department','ae department',
                      'emergency ambulance station','station'},
        'fire': {'fire station','fire station (uk)','fire station (ireland)','station'},
        'police': {'police station','garda station','police station (uk)','station'},
    }
    normalized_name=re.sub(r'\\s+',' ',original_name.casefold()).strip(' .,-')
    is_generic_name=normalized_name in generic_names.get(service,set())
    name_source='OpenStreetMap name'
    display_name='' if is_generic_name else original_name
    if not display_name and service_label:
        # Prefer address road, then nearest named OSM road, then locality.
        nearest_road=nearest_road_name(lat,lon) if not street else ''
        location_name=street or nearest_road or city
        if not street and nearest_road: street=nearest_road
        display_name=f"{location_name} {service_label} Station" if location_name else f"Unnamed {service_label} Station"
        name_source=('Generated from OSM street/address' if tags.get('addr:street') or tags.get('street') else
                     'Generated from nearest mapped road' if nearest_road else
                     'Generated from OSM locality' if city else 'Generic fallback; no road/locality mapped')
    elif not display_name:
        display_name=street+' NHS Hospital' if street else (city+' NHS Hospital' if city else 'NHS Hospital')
        name_source='Generated from OSM street/address' if street else 'Generated from OSM locality'
    props={'service':service,'name':display_name, 'name_source':name_source, 'operator':tags.get('operator',''), 'operator_type':tags.get('operator:type',''), 'osm_type':el['type'],'osm_id':el['id'], 'postcode':tags.get('addr:postcode',''), 'city':city, 'street':street, 'country':tags.get('addr:country','')}
    features.append({'type':'Feature','geometry':{'type':'Point','coordinates':[lon,lat]},'properties':props})
# Supplemental, source-checked operational bases that are missing from the OSM station layer.
# Coordinates are published by the NHS provider directory; the SWASFT area map also lists Warminster.
supplemental_ambulance=[
    {'name':'Warminster Ambulance Station','lat':51.205276,'lon':-2.177739,'operator':'South Western Ambulance Service NHS Foundation Trust','city':'Warminster','postcode':'BA12 9BR','source':'NHS provider directory / SWASFT station map','id':'warminster-ambulance-station'},
    {'name':'Warminster 2 Ambulance Station','lat':51.212899,'lon':-2.190553,'operator':'South Western Ambulance Service NHS Foundation Trust','city':'Warminster','postcode':'BA12 8SR','source':'NHS provider directory','id':'warminster-2-ambulance-station'},
]
for site in supplemental_ambulance:
    lat,lon=site['lat'],site['lon']
    nearby=any(f['properties']['service']=='ambulance' and
               abs(f['geometry']['coordinates'][1]-lat)<0.0015 and
               abs(f['geometry']['coordinates'][0]-lon)<0.002
               for f in features)
    if not nearby:
        props={'service':'ambulance','name':site['name'],'operator':site['operator'],
               'operator_type':'public','osm_type':'manual','osm_id':site['id'],
               'postcode':site['postcode'],'city':site['city'],'country':'GB',
               'source':site['source']}
        features.append({'type':'Feature','geometry':{'type':'Point','coordinates':[lon,lat]},'properties':props})
features.sort(key=lambda f:(f['properties']['service'],f['properties']['name'].casefold()))
counts={k:sum(f['properties']['service']==k for f in features) for k in ['fire','police','ambulance','hospital']}
geo={'type':'FeatureCollection','name':'UK and Ireland Emergency Services','source':'OpenStreetMap','licence':'ODbL 1.0','generated_at':datetime.now(timezone.utc).isoformat(),'features':features}
with open(os.path.join(OUT,'emergency_services.geojson'),'w',encoding='utf-8') as f: json.dump(geo,f,ensure_ascii=False,separators=(',',':'))
for kind,filename in [('fire','fire_stations.csv'),('police','police_stations.csv'),('ambulance','ambulance_stations.csv'),('hospital','hospitals.csv')]:
    with open(os.path.join(OUT,filename),'w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(['name','latitude','longitude','operator','city','postcode','osm_type','osm_id','source','name_source','street'])
        for ft in features:
            p=ft['properties']
            if p['service']==kind:w.writerow([p['name'],ft['geometry']['coordinates'][1],ft['geometry']['coordinates'][0],p['operator'],p['city'],p['postcode'],p['osm_type'],p['osm_id'],p.get('source','OpenStreetMap'),p.get('name_source','Official supplemental location name'),p.get('street','')])
meta={'dataset':'UK and Ireland emergency services','generated_at':geo['generated_at'],'source':'OpenStreetMap contributors','licence':'Open Database License (ODbL) 1.0','counts':counts,'total':len(features),'coverage_note':'OpenStreetMap is community-mapped and is not a complete national register. Selected official ambulance service location lists and source-checked NHS provider records are used for validation and manual supplements; coverage can still vary by area. Not for real emergency dispatch.','supplemental_sources_checked':['https://www.londonambulance.nhs.uk/contact-us/our-locations/','https://www.eastamb.nhs.uk/join-the-team/working-for-us/EEAST-station-list','https://www.secamb.nhs.uk/our-locations/','https://www.wmas.nhs.uk/about-us/locations/','https://www.scottishambulance.com/media/tblnlzo0/foi-24-455-station-list.pdf','https://www.yas.nhs.uk/contact-us/contact-us/','https://www.kidsinaction.org.uk/wp-content/uploads/2024/01/Cornwall-Ambulance-Station-Map-2023.pdf'],'manual_ambulance_locations':2,'station_names_generated_from_street_or_locality':sum(1 for ft in features if ft['properties'].get('name_source') in ('Generated from OSM street/address','Generated from nearest mapped road','Generated from OSM locality'))}
with open(os.path.join(OUT,'metadata.json'),'w',encoding='utf-8') as f:json.dump(meta,f,indent=2)
print('Dataset generated:',counts,'TOTAL',len(features))
