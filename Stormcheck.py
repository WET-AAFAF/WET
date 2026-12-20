# UU Storm overflow
import csv, requests, json
from datetime import datetime

overflow = [[None for _ in range (2)] for _ in range(1000)]

# open historic file
count = 0

with open('ambleside_storm.csv', 'r') as csvfile:

	readCSV = csv.reader(csvfile, delimiter=',')
	for row in readCSV:
		if row[3] == "Start":
			overflow[count][0] = datetime.strptime(row[4],'%Y-%m-%dT%H:%M:%S.%fZ')
		elif row[3] == "Stop":
			overflow[count][1] = datetime.strptime(row[4],'%Y-%m-%dT%H:%M:%S.%fZ')
			count = count + 1
		else:
			break

# get current status and decide whether to add to list
url = "https://services5.arcgis.com/5eoLvR0f8HKb7HWP/arcgis/rest/services/UU_Storm_Overflow_Status/FeatureServer/0/query?where=&fullText=&objectIds=514&time=&geometry=&geometryType=esriGeometryEnvelope&inSR=&spatialRel=esriSpatialRelIntersects&resultType=none&distance=0.0&units=esriSRUnit_Meter&relationParam=&returnGeodetic=false&outFields=OBJECTID%2CStatusStart%2CCurrent_State%2CDescription%2CLatestEventEnd%2CLatestEventStart&returnGeometry=false&featureEncoding=esriDefault&multipatchOption=xyFootprint&maxAllowableOffset=&geometryPrecision=&outSR=102100&defaultSR=&datumTransformation=&applyVCSProjection=false&returnIdsOnly=false&returnUniqueIdsOnly=false&returnCountOnly=false&returnExtentOnly=false&returnQueryGeometry=false&returnDistinctValues=false&cacheHint=false&orderByFields=&groupByFieldsForStatistics=&outStatistics=&having=&resultOffset=&resultRecordCount=&returnZ=false&returnM=false&returnTrueCurves=false&returnExceededLimitFeatures=true&quantizationParameters=&sqlFormat=none&f=json&token="

data = requests.get(url)
json_error = 0
try: # Miss out if decode error
    json_data = data.json()
except json.JSONDecodeError as e:
    json_error = 1	
    print("UU Storm overflow JSON error: " + str(e))

if json_error == 0:
  status = json_data["features"][0]["attributes"]["Current_State"]
  statusstarttime = datetime.fromtimestamp(int(json_data["features"][0]["attributes"]["StatusStart"])/1000)
  latesteventstarttime = datetime.fromtimestamp(int(json_data["features"][0]["attributes"]["LatestEventStart"])/1000)
  if status == "Spill":
    latesteventstarttime = datetime.now()
  else:
    latesteventendtime = datetime.fromtimestamp(int(json_data["features"][0]["attributes"]["LatestEventEnd"])/1000)

  if status == "Spill":
    if overflow[count-1][0] != statusstarttime: # if new spill
      overflow[count][0] = statusstarttime
      overflow[count][1] = datetime.now()
      count = count + 1
    else: # continuing spill from last time
      overflow[count-1][1] = datetime.now()
  else: # not spilling 
    if latesteventstarttime == overflow[count-1][0]: # record aligns to last one recorded
      if latesteventendtime != overflow[count-1][1]: # update endtime if different
        overflow[count-1][1] = latesteventendtime
    else: # new spill record
      overflow[count][0] = latesteventstarttime
      overflow[count][1] = latesteventendtime
      count = count + 1

  # write new file
  with open("ambleside_storm.csv","w") as f:
    writer=csv.writer(f)
    for i in range(0,count):
      writer.writerow(["UU-UUP00114","Ambleside WWTW","River Rothay","Start",datetime.strftime(overflow[i][0],'%Y-%m-%dT%H:%M:%S.%fZ'),datetime.strftime(overflow[i][0],'%d/%m/%Y, %H:%M:%S')])
      writer.writerow(["UU-UUP00114","Ambleside WWTW","River Rothay","Stop",datetime.strftime(overflow[i][1],'%Y-%m-%dT%H:%M:%S.%fZ'),datetime.strftime(overflow[i][1],'%d/%m/%Y, %H:%M:%S')])
    f.close()
