import json,requests, time, math, csv, statistics
from datetime import datetime 
from datetime import date, timedelta
from collections import defaultdict

#set global variables
peak15minraintrigger = 1.48 # min rainfall in 15 min to count as peak

# bacteriological growth in manure
manure_ecoli = (
1.00, 1.00, 1.90, 2.70, 3.43, 4.08, 4.66, 5.18, 5.66, 6.08, 6.46, 6.80, 7.10, 7.38, 7.62, 7.84, 8.04, 8.22, 8.38, 8.53, 8.65, 8.77, 8.87, 8.97, 9.05, 9.13, 9.20, 9.26, 9.31, 9.36, 9.40
) # growth of EColi in manure
manure_ie = (
1.00, 1.00, 2.09, 3.28, 4.57, 5.97, 7.51, 9.18, 11.00, 12.98, 15.13, 17.48, 20.04, 22.83, 25.87, 29.17, 32.78, 36.70, 40.97, 45.62, 50.69, 56.21, 62.23, 68.78, 75.91, 83.68, 92.15, 101.36, 111.40, 122.34, 134.25
) # growth of IE in manure
manure_dry_day = 2 # Rainfall less than this in mm is a dry day

#average solar energy for each month in kWh/m2/day
solar_energy = [2.8, 3.1, 7.4, 17.0, 19.7, 15.5, 16.7, 15.0, 9.4, 4.7, 2.4, 1.9]

# inactivation parameters
q10_ecoli = 1.783
q10_ie = 1.496
k20_dull_ecoli = 0.504
k20_dull_ie = 0.374
k20_sunny_ecoli = 0.728
k20_sunny_ie = 0.997
k20_slope = 0.75
k20_sunny_day = 20

# Official Westmorland and Furness Council school holiday ranges
# Includes weekends bordering each break; covers Spring 2025 through Summer 2029
wf_school_holidays = [
    # 2024-2025 (2025 portion)
    (date(2024, 12, 20), date(2025, 1, 7), "Christmas Holiday 2024/25"),
    (date(2025, 2, 15), date(2025, 2, 23), "February Half Term 2025"),
    (date(2025, 4, 5), date(2025, 4, 21), "Easter Holiday 2025"),
    (date(2025, 5, 5), date(2025, 5, 5), "Early May Bank Holiday 2025"),
    (date(2025, 5, 24), date(2025, 6, 1), "May Half Term 2025"),
    (date(2025, 7, 19), date(2025, 9, 2), "Summer Holiday 2025"),
    # 2025-2026
    (date(2025, 10, 25), date(2025, 11, 2), "October Half Term 2025"),
    (date(2025, 12, 20), date(2026, 1, 6), "Christmas Holiday 2025/26"),
    (date(2026, 2, 14), date(2026, 2, 22), "February Half Term 2026"),
    (date(2026, 3, 28), date(2026, 4, 12), "Easter Holiday 2026"),
    (date(2026, 5, 4), date(2026, 5, 4), "Early May Bank Holiday 2026"),
    (date(2026, 5, 23), date(2026, 5, 31), "May Half Term 2026"),
    (date(2026, 7, 18), date(2026, 9, 1), "Summer Holiday 2026"),
    # 2026-2027
    (date(2026, 10, 24), date(2026, 11, 1), "October Half Term 2026"),
    (date(2026, 12, 19), date(2027, 1, 4), "Christmas Holiday 2026/27"),
    (date(2027, 2, 13), date(2027, 2, 21), "February Half Term 2027"),
    (date(2027, 3, 26), date(2027, 4, 11), "Easter Holiday 2027"),
    (date(2027, 5, 3), date(2027, 5, 3), "Early May Bank Holiday 2027"),
    (date(2027, 5, 29), date(2027, 6, 6), "May Half Term 2027"),
    (date(2027, 7, 17), date(2027, 9, 5), "Summer Holiday 2027"),
    # 2027-2028
    (date(2027, 10, 23), date(2027, 10, 31), "October Half Term 2027"),
    (date(2027, 12, 18), date(2028, 1, 4), "Christmas Holiday 2027/28"),
    (date(2028, 2, 12), date(2028, 2, 20), "February Half Term 2028"),
    (date(2028, 4, 1), date(2028, 4, 17), "Easter Holiday 2028"),
    (date(2028, 5, 1), date(2028, 5, 1), "Early May Bank Holiday 2028"),
    (date(2028, 5, 27), date(2028, 6, 4), "May Half Term 2028"),
    (date(2028, 7, 21), date(2028, 9, 5), "Summer Holiday 2028"),
    # 2028-2029 (Summer 2029 end date pending 2029/30 release)
    (date(2028, 10, 28), date(2028, 11, 5), "October Half Term 2028"),
    (date(2028, 12, 21), date(2029, 1, 3), "Christmas Holiday 2028/29"),
    (date(2029, 2, 17), date(2029, 2, 25), "February Half Term 2029"),
    (date(2029, 3, 30), date(2029, 4, 16), "Easter Holiday 2029"),
    (date(2029, 5, 7), date(2029, 5, 7), "Early May Bank Holiday 2029"),
    (date(2029, 5, 26), date(2029, 6, 3), "May Half Term 2029"),
    (date(2029, 7, 21), date(2029, 9, 2), "Summer Holiday 2029 (Est. End)"),
]

# visitor numbers
shols_weekend_const = 80.637
shols_weekend_slope = 0.66896
shols_weekday_const = 57.978
shols_weekday_slope = 0.75152
sterm_weekend_const = 62.715
sterm_weekend_slope = 1.02456
sterm_weekday_const = 47.053
sterm_weekday_slope = 0.64024
visitor_max = 125

# routine for calculating visitor percentage from date and holidays
def calc_visitor(check_date: date, sunshine: float) -> float:
	visitor_const = 0
	visitor_slope = 0
	is_holiday = 0
	for start, end, label in wf_school_holidays:
		if start <= check_date <= end: # is school holiday
			is_holiday = 1
	if check_date.weekday() >= 5:  # Weekend
		if is_holiday == 0: # term-time
			visitor_const = sterm_weekend_const
			visitor_slope = sterm_weekend_slope
		else: # holiday
			visitor_const = shols_weekend_const
			visitor_slope = shols_weekend_slope
	else: #weekday
		if is_holiday == 0: # term-time
			visitor_const = sterm_weekday_const
			visitor_slope = sterm_weekday_slope
		else: # holiday
			visitor_const = shols_weekday_const
			visitor_slope = shols_weekday_slope

	visitor_pct = (sunshine*visitor_slope + visitor_const)/visitor_max
		
	return (visitor_pct)


# storm overflow
storm_cfu = 6000000*1843*0.9/3600/24 # cfu in storm overflow
wind_from = 160 # start direction for wind for overflow to affect waterhead
wind_to = 220 # end direction for wind for overflow to affact waterhead

# setup date range
reporting_start = date(2026,1,1)
reporting_end = date.today()
daynum = (reporting_end - reporting_start).days #number of days for queries
report_num = 0 # day to start querying from if existing proxy data is less than 30 days old
reporting_date = [date.today()] * (daynum+1)
for i in range (0,daynum):
	reporting_date[i] = reporting_start + timedelta(i)

# setup array variables
cumrain = [0] * (daynum+1) #total rainfall for day
peakrain = [0] * (daynum+1) #peak rainfall for day
watertemp = [0] * (daynum+1) #water temperature
daysolar = [0] * (daynum+1) #solar energy
daywind = [0] * (daynum+1) #wind direction
inactive_ecoli = [0] * (daynum+1) # fraction ecoli left alive after day
inactive_ie = [0] * (daynum+1) #fraction ie left alive after day
flow = [0] * (daynum+1) # calculated Brathay and Rothay flow in m3/s
overflow_proxy = [0] * (daynum+1) #storm overflow cfu proxy
dayrain = [0] * (30+daynum) # daily rainfall for calculation of drydays 
dry_day = [0] * (daynum+1) # number of drydays 
visitor = [0] * (daynum+1) # visitor proxy
drains = [0] * (daynum+1) # drain proxy
urban = [0] * (daynum+1) # urban proxy
rural_ec = [0] * (daynum+1) # rural proxy for ecoli
rural_ie = [0] * (daynum+1) # rural proxy for ie
overflow = [[None for _ in range(2)] for _ in range(1000)] # store 1000 storm overflow events
measurements = [[0 for _ in range(2)] for _ in range (daynum+1)] #store measurements for days
pollution_limit = 100 # If measurement is more than limit higher, then bacterial score is adjusted
overall_json_error = 0 # if any of the json queries fail, then set to 1 and don't update proxies
status_storm = ["CLEAR"] * (daynum+1)

# get range date strings for last daynum days - has to be day before for mindate and day after for maxdate
from datetime import date, timedelta
mindate = str(reporting_start - timedelta(1))
min30date = str(reporting_start - timedelta(31)) #get extra 30 days data for dryday calc
maxdate = str(reporting_end)

# Get last proxy values

# open historic file
proxy_count = 0
proxy_date = reporting_start

with open('proxies.csv', 'r') as csvfile:

	readCSV = csv.reader(csvfile, delimiter=',')
	for row in readCSV:
		if proxy_count > 0: #ignore header row
			proxy_date = datetime.strptime(row[0],'%Y-%m-%d').date()
			proxy_index = (proxy_date - reporting_start).days
			if proxy_index >= 0 and proxy_index <= daynum:
				drains[proxy_index] = float(row[1])
				urban[proxy_index] = float(row[2])
				overflow_proxy[proxy_index] = float(row[3])
				rural_ec[proxy_index] = float(row[4])
				rural_ie[proxy_index] = float(row[5])
				visitor[proxy_index] = float(row[6])
				inactive_ecoli[proxy_index] = float(row[7])
				inactive_ie[proxy_index] = float(row[8])
		else:
			proxy_count = 1


if (reporting_end - proxy_date).days < 30: # if existing proxy data is less than 30 days old, then only replace last 30 days of data
	mindate = str(reporting_end - timedelta(31))
	min30date = str(reporting_end - timedelta(61)) #get extra 30 days data for dryday calc
	report_num = daynum - 30


# Brathay rainfall
url = "https://environment.data.gov.uk/hydrology/id/measures/83e1eafc-df1d-4378-a288-16d22bec4945-rainfall-t-900-mm-qualified/readings.json?min-date=" + mindate + "&max-date=" + maxdate

data = requests.get(url)
json_error = 0
try: # Miss out if decode error
    json_data = data.json()
except json.JSONDecodeError as e:
    json_error = 1
    overall_json_error = 1
    print("Rainfall JSON error: " + str(e))


# 15 minute data so need to average over 96 entries for total rain and 4 entries for hourly rain
# print("Hourly and Peak rainfall for last 5 days")
range_index = report_num*96 # count to allow for a missing record - needs to start at report number
for i in range(report_num,daynum):
	if json_error == 0:
		daydate=json_data["items"][i*96-range_index]["date"]
		for j in range(0,24):
			recdatetime=json_data["items"][i*96+j*4-range_index]["dateTime"]
			rechour=recdatetime[11] + recdatetime[12]
			for k in range(0,4):
#				print (daydate + ":" + rechour + ":" + str(k))
#				print (json_data["items"][i*96+j*4+k-range_index])
				try:
					rain_15 = json_data["items"][i*96+j*4+k-range_index]["value"]
				except KeyError:
					rain_15 = 0
				tempdatetime=json_data["items"][i*96+j*4+k-range_index]["dateTime"]
				if tempdatetime[11]+tempdatetime[12] == rechour:
					cumrain[i]=cumrain[i]+rain_15
					if rain_15 > peak15minraintrigger:
						peakrain[i] = peakrain[i] + rain_15 - peak15minraintrigger
				else:
					range_index = range_index + 1
#					print ("Break at: " + daydate + ":" + rechour + ":" + str(k))
					break

#		print("Day: " + daydate + " Total: " + str(round(cumrain[i],2)) + " Peak:" + str(round(peakrain[i],2)) )
	else:
		cumrain[i] = 0
		peakrain[i] = 0

# get last 30 days beyond last day data to check for dry days
url = "https://environment.data.gov.uk/hydrology/id/measures/83e1eafc-df1d-4378-a288-16d22bec4945-rainfall-t-86400-mm-qualified/readings.json?min-date=" + min30date + "&max-date=" + maxdate

data = requests.get(url)
json_error = 0
try: # Miss out if decode error
    json_data = data.json()
except json.JSONDecodeError as e:
    json_error = 1
    overall_json_error = 1
    print("Daily rain JSON error: " + str(e))

# print ("Daily rain data")

if json_error == 0:
	for i in range(report_num,30+daynum-2):
		daydate=json_data["items"][i-report_num]["date"]
		dayrain[i]=json_data["items"][i-report_num]["value"]

dayrain[30+daynum-2] = cumrain[daynum-2]
dayrain[30+daynum-1] = cumrain[daynum-1]

for i in range (report_num,daynum):
	dr_day = 0
	if dayrain[30+i-1] > manure_dry_day:
		for j in range (1,30):
			if dayrain[30+i-1-j]<=manure_dry_day:
				dr_day=dr_day+1
			else:
				break
		dry_day[i] = dr_day
	else:
		dry_day[i] = 0

for i in range (report_num,daynum-1): # work backwards from current date - 1
	if dry_day[daynum-1-i] < dry_day[daynum-2-i]: # if day before is larger then duplicate 
		dry_day[daynum-1-i] = dry_day[daynum-2-i] # forumlae work on two days for dry day

# Windermere temperature taken from the Leven
url = "https://environment.data.gov.uk/hydrology/id/measures/E08160A-temp-i-subdaily-C/readings.json?min-date=" + mindate + "&max-date=" + maxdate

data = requests.get(url)
json_error = 0
try: # Miss out if decode error
    json_data = data.json()
except json.JSONDecodeError as e:
    json_error = 1	
    overall_json_error = 1
    print("Windermere temperature JSON error: " + str(e))

# hourly data - group readings by date and average them so missing or extra records can't knock the indexing out of step
temps_by_day = defaultdict(list)
if json_error==0:
	for item in json_data["items"]:
		if "value" in item:
			temps_by_day[item["date"]].append(item["value"])
last_temp = 10 # default if no reads
for i in range(report_num,daynum):
	readings = temps_by_day.get(str(reporting_date[i]))
	if readings:
		watertemp[i] = sum(readings)/len(readings)
		last_temp = watertemp[i]
	else:
		watertemp[i] = last_temp

# Wind and Solar taken from visualcrossing

url = "https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline/LA22%209EX/" + mindate + "/" + maxdate + "?unitGroup=uk&key=ZP69YLN58JSVF8RLDLJSAXXVP&contentType=json&elements=datetime,winddir,solarenergy&include=days"
# print (url)
data = requests.get(url)
json_error = 0
try: # Miss out if decode error
    json_data = data.json()
except json.JSONDecodeError as e:
    json_error = 1	
    overall_json_error = 1
    print("Visual Crossing JSON error: " + str(e))

# print("Ambleside solar and wind direction for last 5 days")
for i in range(report_num+1,daynum+1):
	if json_error == 0:
		daydate=json_data["days"][i-report_num]["datetime"]
		daysolar[i-1]=json_data["days"][i-report_num]["solarenergy"]
		daywind[i-1]=json_data["days"][i-report_num]["winddir"]
	else:
		daydate = reporting_date[i-1]
		daymonth = daydate.month
		daysolar[i-1] = solar_energy[daymonth-1] # average solar energy for month
		daywind[i-1] = 210 # wind from SW

# calculate visitor numbers - note calculation based on last two days' sunshine
	if i == report_num+1:
		visitor[i-1] = calc_visitor((reporting_end - timedelta(daynum-i+1)), daysolar[i-1]*2)
	else:
		visitor[i-1] = calc_visitor((reporting_end - timedelta(daynum-i+1)), (daysolar[i-1]+daysolar[i-2]))

#print(daydate + " : Solar: " + str(daysolar[i-1]) + " : Wind: " + str(daywind[i-1]) + " : Tourist: " + str(visitor[i-1]))

# calculate inactivation
for i in range(report_num,daynum):
	if daysolar[i]<=k20_sunny_day*k20_slope:
		k20_ecoli = k20_dull_ecoli
		k20_ie = k20_dull_ie
	elif daysolar[i]>k20_sunny_day:
		k20_ecoli = k20_sunny_ecoli
		k20_ie = k20_sunny_ie
	else:
		k20_ecoli = k20_dull_ecoli+(k20_sunny_ecoli-k20_dull_ecoli)*(daysolar[i]-k20_sunny_day*k20_slope)/(k20_sunny_day*(1-k20_slope))
		k20_ie = k20_dull_ie+(k20_sunny_ie-k20_dull_ie)*(daysolar[i]-k20_sunny_day*k20_slope)/(k20_sunny_day*(1-k20_slope))
	
	inactive_ecoli[i] = math.exp(-1*q10_ecoli**((watertemp[i]-20)/10)*k20_ecoli)
	inactive_ie[i] = math.exp(-1*q10_ie**((watertemp[i]-20)/10)*k20_ie)

#	print ("Date: " + str(reporting_date[i]) + " Inactivation e.Coli " + str(round(inactive_ecoli[i],2)) + " Inactivation IE " + str(round(inactive_ie[i],2)))
	
# flow data for Rothay and Brathay is 3 days behind - get Rothay level and calculate flow from that
url = "https://environment.data.gov.uk/hydrology/id/measures/c94e98db-7594-4a48-9c24-d1e8a8d54bbf-level-i-900-m-qualified/readings.json?min-date=" + mindate + "&max-date=" + maxdate

data = requests.get(url)
json_error = 0
try: # Miss out if decode error
    json_data = data.json()
except json.JSONDecodeError as e:
    json_error = 1	
    overall_json_error = 1
    print("Rothay flow JSON error: " + str(e))

# 15 minute data so need to average over 96 entries
# print("Total Rothay and Brathay Flow for last 5 days")
range_index = report_num*96 # count to allow for a missing record - needs to start at report number
for i in range(report_num,daynum):
	if json_error == 0:
		daydate=json_data["items"][i*96-range_index]["date"]
		cumlevel = 0
		reccount = 0
		for j in range(0,96):
			if json_data["items"][i*96+j-range_index]["date"] == daydate:
				cumlevel=cumlevel+json_data["items"][i*96+j-range_index]["value"]
				reccount = reccount + 1
			else:
				range_index = range_index + 1
				break

		flow[i] = 2.0322*(100.24*cumlevel**2/reccount**2 - 8.0091*cumlevel/reccount + 0.2402) + 0.51
	else:
		flow[i] = 10 # set a typical value if no data

#	print(daydate + " : " + str(round(flow[i],2)))


# UU Storm overflow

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

# determine if currently discharging and if so add to list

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
	statusstart = date.fromtimestamp(int(json_data["features"][0]["attributes"]["StatusStart"])/1000)
	statusstarttime = datetime.fromtimestamp(int(json_data["features"][0]["attributes"]["StatusStart"])/1000)

	if status == "Spill":
		temp_date = datetime.fromtimestamp(int(json_data["features"][0]["attributes"]["StatusStart"])/1000)
		if overflow[count-1][0] == temp_date:
			overflow[count-1][1] = datetime.now()
		else:
			overflow[count][0] = temp_date
			overflow[count][1] = datetime.now()
			count = count + 1
		overflow_message = "SPILLING"
	else:
		overflow_message = ""
else:
	overflow_message = ""

# calculate each storm overflow percentage for each day

for i in range (report_num,daynum):
	overflow_proxy[i]=0
	for j in range (0,count):
		check_date = reporting_end - timedelta(daynum-i)

		if overflow[j][0].date() <= check_date <= overflow[j][1].date(): # is in overflow
			if check_date > overflow[j][0].date() and check_date < overflow[j][1].date(): #full day discharge
				overflow_proxy[i] = 1
			elif check_date == overflow[j][0].date() and check_date == overflow[j][1].date(): #single day discharge
				overflow_proxy[i] = overflow_proxy[i] + (overflow[j][1].hour - overflow[j][0].hour)/24
			elif check_date == overflow[j][0].date(): #starts on day
				overflow_proxy[i] = overflow_proxy[i] + 1 - overflow[j][0].hour/24
			else: # ends on day
				overflow_proxy[i] = overflow_proxy[i] + overflow[j][1].hour/24
			status_storm[i] = "SPILLING"
#	print ("Day: " + str(check_date) + " Overflow CFU " + str(round(overflow_proxy[i],2)))

# Get existing measurements

# open historic file
measurement_count = 0

with open('measurements.csv', 'r') as csvfile:

	readCSV = csv.reader(csvfile, delimiter=',')
	for row in readCSV:
		if measurement_count > 0: #ignore header
			measurement_date = datetime.strptime(row[0],'%d-%b-%y').date()
			measurement_index = (measurement_date - reporting_start).days
			if measurement_index >= 0 and measurement_index <= daynum:
				measurements[measurement_index][0] = int(row[1])
				measurements[measurement_index][1] = int(row[2])
		else:
			measurement_count = 1

# Calculate proxies in range of report_num to daynum
carry_forward_proxy = 0
for i in range(report_num,daynum):
	drains[i] = peakrain[i] * visitor [i]
	urban[i] = cumrain[i] * visitor [i]
	rural_ec[i] = cumrain[i] * manure_ecoli[dry_day[i]]
	rural_ie[i] = cumrain[i] * manure_ie[dry_day[i]]
	
	if i < daynum-1 and daywind[i+1]>= wind_from and daywind[i+1]<= wind_to:
		new_carry_forward_proxy = storm_cfu/flow[i]*overflow_proxy[i]
	else:
		new_carry_forward_proxy = 0
		
	if daywind[i]>= wind_from and daywind[i]<= wind_to:
		overflow_proxy[i] = storm_cfu/flow[i]*overflow_proxy[i] + carry_forward_proxy
	else:
		overflow_proxy[i] = carry_forward_proxy
		
	carry_forward_proxy = new_carry_forward_proxy

if overall_json_error == 0: # only update proxies if all json queries were successful
	with open("proxies.csv", "w") as f:
		writer = csv.writer(f)
		writer.writerow(["Date","Drains","Urban","Storm","Rural EC","Rural IE","Recreation","EC Active","IE Active"])
		for i in range(0,daynum):
			writer.writerow ([reporting_date[i], round(drains[i],4), round(urban[i],4), int(round(overflow_proxy[i],0)), round(rural_ec[i],4), round(rural_ie[i],4), round(visitor[i],4), round(inactive_ecoli[i],4), round(inactive_ie[i],4)] )
		f.close()
else:
	with open("proxies_error.csv", "w") as f:
		writer = csv.writer(f)
		writer.writerow(["Date","Drains","Urban","Storm","Rural EC","Rural IE","Recreation","EC Active","IE Active"])
		for i in range(0,daynum):
			writer.writerow ([reporting_date[i], round(drains[i],4), round(urban[i],4), int(round(overflow_proxy[i],0)), round(rural_ec[i],4), round(rural_ie[i],4), round(visitor[i],4), round(inactive_ecoli[i],4), round(inactive_ie[i],4)] )
		f.close()

	
# Calculate Cfu loads for e.coli

# [ T-4 , T-3 , T-2 , T-1 , T ]
drains_weight_ecoli = [ 0 , 1.585488869 , 0 , 1.83493757 , 2.400240057 ]
urban_weight_ecoli = [ 0 , 0 , 0 , 0 , 0 ]
storm_weight_ecoli = [ 0 , 0 , 0 , 0.085431396 , 0 ]
rural_weight_ecoli = [ 0 , 0.20780669 , 0.943759891 , 0 , 0 ]
recreation_weight_ecoli = [ 0 , 0 , 0 , 0 , 0 ]
ecoli_slope = 1.21092
ecoli_const = 12.9

# set arrays to zero
total_cfu_load_ecoli = [0] * (daynum+1) # daily cfu load for ecoli
total_cfu_ecoli = [0] * (daynum+1) # daily cumulative cfu for ecoli

for i in range (0,daynum):
	for j in range (0,5):
		if i-4+j >=0: # calculate weighted score
			total_cfu_load_ecoli[i] = total_cfu_load_ecoli[i] + drains[i-4+j] * drains_weight_ecoli[j] + urban[i-4+j] * urban_weight_ecoli[j] + overflow_proxy[i-4+j] * storm_weight_ecoli[j] + rural_ec[i-4+j] * rural_weight_ecoli[j] + visitor[i-4+j] * recreation_weight_ecoli[j]

for i in range (0,daynum):
	if i == 0:	
		total_cfu_ecoli[i] = total_cfu_load_ecoli[i]
	else:
		total_cfu_ecoli[i] = total_cfu_ecoli[i-1]*inactive_ecoli[i] + total_cfu_load_ecoli[i] #inactivate bacteria
	if measurements[i][0] - total_cfu_ecoli[i] > pollution_limit:
		total_cfu_ecoli[i] = (measurements[i][0]+ecoli_const)/ecoli_slope  # set ecoli to measurement if gap is greater than pollution limit

with open("ecoli.csv","w") as f:
	writer=csv.writer(f)
	writer.writerow(["Date","Ecoli Load","Ecoli Cumulative"])
	for i in range (0,daynum):
		if total_cfu_ecoli[i] < ecoli_const/ecoli_slope:
			total_cfu_ecoli[i] = 1
		else:
			total_cfu_ecoli[i] = total_cfu_ecoli[i] * ecoli_slope - ecoli_const # adjust to best-fit line

		writer.writerow ([reporting_date[i], int(round(total_cfu_load_ecoli[i],0)), int(round(total_cfu_ecoli[i],0))])
	f.close()

# Calculate Cfu loads for IE

# [ T-4 , T-3 , T-2 , T-1 , T ]
drains_weight_ie = [ 0 , 0 , 0 , 0 , 0 ]
urban_weight_ie = [ 0 , 0 , 0 , 0 , 0.448073348 ]
storm_weight_ie = [ 0 , 0 , 0 , 0 , 0 ]
rural_weight_ie = [ 0.199878617 , 0 , 0 , 0.035316627 , 0.21950165 ]
recreation_weight_ie = [ 0 , 0 , 0 , 0 , 0.320168225 ]
ie_slope = 1.58899
ie_const = 19.0

# set arrays to zero
total_cfu_load_ie = [0] * (daynum+1) # daily cfu load for ie
total_cfu_ie = [0] * (daynum+1) # daily cumulative cfu for ie

for i in range (0,daynum):
	for j in range (0,5):
		if i-4+j >= 0: # calculate weighted scores
			total_cfu_load_ie[i] = total_cfu_load_ie[i] + drains[i-4+j] * drains_weight_ie[j] + urban[i-4+j] * urban_weight_ie[j] + overflow_proxy[i-4+j] * storm_weight_ie[j] + rural_ie[i-4+j] * rural_weight_ie[j] + visitor[i-4+j] * recreation_weight_ie[j]

for i in range (0,daynum):
	if i == 0:	
		total_cfu_ie[i] = total_cfu_load_ie[i]
	else:
		total_cfu_ie[i] = total_cfu_ie[i-1]*inactive_ie[i] + total_cfu_load_ie[i] #inactivate bacteria
	if measurements[i][1] - total_cfu_ie[i] > pollution_limit:
		total_cfu_ie[i] = (measurements[i][1]+ie_const)/ie_slope # set ie to measurement if gap is greater than pollution limit

with open("ie.csv","w") as f:
	writer=csv.writer(f)
	writer.writerow(["Date","IE Load","IE Cumulative"])
	for i in range (0,daynum):
		if total_cfu_ie[i] < ie_const/ie_slope:
			total_cfu_ie[i] = 1
		else:
			total_cfu_ie[i] = total_cfu_ie[i] * ie_slope - ie_const # adjust to best-fit line

		writer.writerow ([reporting_date[i], int(round(total_cfu_load_ie[i],0)), int(round(total_cfu_ie[i],0))])
	f.close()

# Calculate 8-day scores

#set us epa limits
excellent_ecoli = 250
good_ecoli = 500
sufficient_ecoli = 500
excellent_ie = 100
good_ie = 200
sufficient_ie = 185
caution_mean_ecoli = 100
fail_mean_ecoli = 126
caution_stv_ecoli = 320
fail_stv_ecoli = 410
caution_mean_ie = 30
fail_mean_ie = 35
caution_stv_ie = 110
fail_stv_ie = 130
number_epa_days = 8
log_normal_90th = 1.28155
log_normal_95th = 1.64485

# initialise arrays
# eightday_mean_ecoli = [0] * (daynum+1)
eightday_90th_ecoli = [0] * (daynum+1)
eightday_95th_ecoli = [0] * (daynum+1)
# eightday_mean_ie = [0] * (daynum+1)
eightday_90th_ie = [0] * (daynum+1)
eightday_95th_ie = [0] * (daynum+1)
# status_mean_ecoli = [""] * (daynum+1)
# status_90th_ecoli = [""] * (daynum+1)
status_ecoli = [""] * (daynum+1)
# status_mean_ie = [""] * (daynum+1)
# status_90th_ie = [""] * (daynum+1)
status_ie = [""] * (daynum+1)

with open("status.csv","w") as f:
	writer=csv.writer(f)
	writer.writerow(["Date","EC 95th","EC 90th","EC Status","IE 95th","IE 90th","IE Status","Overall Status","Storm Status"])
#	writer.writerow(["Date","EC Mean","EC Mean Status","EC STV","EC STV Status","IE Mean","IE Mean Status","IE STV","IE STV Status","Overall Status"])
	for i in range (number_epa_days,daynum):
		eightday_score_ecoli = [0] * number_epa_days
		eightday_score_ie = [0] * number_epa_days
		for j in range (0,number_epa_days):
			eightday_score_ecoli[j] = math.log10(total_cfu_ecoli[i-8+j])
			eightday_score_ie[j] = math.log10(total_cfu_ie[i-8+j])
#		eightday_mean_ecoli[i] = 10**statistics.mean(eightday_score_ecoli)
		eightday_90th_ecoli[i] = 10**(statistics.mean(eightday_score_ecoli)+statistics.stdev(eightday_score_ecoli)*log_normal_90th)
		eightday_95th_ecoli[i] = 10**(statistics.mean(eightday_score_ecoli)+statistics.stdev(eightday_score_ecoli)*log_normal_95th)
#		if eightday_mean_ecoli[i] >= fail_mean_ecoli:
#			status_mean_ecoli[i] = "FAIL"
#		elif eightday_mean_ecoli[i] >= caution_mean_ecoli:
#			status_mean_ecoli[i] = "CAUTION"
#		else:
#			status_mean_ecoli[i] = "PASS"
#		if eightday_90th_ecoli[i] >= fail_stv_ecoli:
#			status_stv_ecoli[i] = "FAIL"
#		elif eightday_90th_ecoli[i] >= caution_stv_ecoli:
#			status_stv_ecoli[i] = "CAUTION"
#		else:
#			status_stv_ecoli[i] = "PASS"

		if eightday_95th_ecoli[i] < excellent_ecoli:
			status_ecoli[i] = "EXCELLENT"
		elif eightday_95th_ecoli[i] < good_ecoli:
			status_ecoli[i] = "GOOD"
		elif eightday_90th_ecoli[i] < sufficient_ecoli:
			status_ecoli[i] = "SUFFICIENT"
		else:
			status_ecoli[i] = "POOR"
			
#		eightday_mean_ie[i] = 10**statistics.mean(eightday_score_ie)
		eightday_90th_ie[i] = 10**(statistics.mean(eightday_score_ie)+statistics.stdev(eightday_score_ie)*log_normal_90th)
		eightday_95th_ie[i] = 10**(statistics.mean(eightday_score_ie)+statistics.stdev(eightday_score_ie)*log_normal_95th)
#		if eightday_mean_ie[i] >= fail_mean_ie:
#			status_mean_ie[i] = "FAIL"
#		elif eightday_mean_ie[i] >= caution_mean_ie:
#			status_mean_ie[i] = "CAUTION"
#		else:
#			status_mean_ie[i] = "PASS"
#		if eightday_90th_ie[i] >= fail_stv_ie:
#			status_stv_ie[i] = "FAIL"
#		elif eightday_90th_ie[i] >= caution_stv_ie:
#			status_stv_ie[i] = "CAUTION"
#		else:
#			status_stv_ie[i] = "PASS"

		if eightday_95th_ie[i] < excellent_ie:
			status_ie[i] = "EXCELLENT"
		elif eightday_95th_ie[i] < good_ie:
			status_ie[i] = "GOOD"
		elif eightday_90th_ie[i] < sufficient_ie:
			status_ie[i] = "SUFFICIENT"
		else:
			status_ie[i] = "POOR"
				
#		if status_mean_ecoli[i] == "FAIL" or status_stv_ecoli[i] == "FAIL" or status_mean_ie[i] == "FAIL" or status_stv_ie[i] == "FAIL":
#			overall_status = "FAIL"
#		elif status_mean_ecoli[i] == "CAUTION" or status_stv_ecoli[i] == "CAUTION" or status_mean_ie[i] == "CAUTION" or status_stv_ie[i] == "CAUTION":
#			overall_status = "CAUTION"
#		else:
#			overall_status = "PASS"

		if status_ecoli[i] == "POOR" or status_ie[i] == "POOR":
			overall_status = "POOR"
		elif status_ecoli[i] == "SUFFICIENT" or status_ie[i] == "SUFFICIENT":
			overall_status = "SUFFICIENT"
		elif status_ecoli[i] == "GOOD" or status_ie[i] == "GOOD":
			overall_status = "GOOD"
		else: 
			overall_status = "EXCELLENT"

		if status_storm[i] == "SPILLING":
			overall_status = "SPILLING"

#		writer.writerow ([reporting_date[i], int(round(eightday_mean_ecoli[i],0)), status_mean_ecoli[i], int(round(eightday_stv_ecoli[i],0)), status_stv_ecoli[i], int(round(eightday_mean_ie[i],0)), status_mean_ie[i], int(round(eightday_stv_ie[i],0)), status_stv_ie[i], overall_status])
		writer.writerow ([reporting_date[i], int(round(eightday_95th_ecoli[i],0)), int(round(eightday_90th_ecoli[i],0)), status_ecoli[i], int(round(eightday_95th_ie[i],0)), int(round(eightday_90th_ie[i],0)), status_ie[i], overall_status, status_storm[i]])
	f.close()
	
with open("message.txt","w",encoding="utf-8") as f:
	if overflow_message != "":
		f.write(overflow_message)
	elif overall_status == "EXCELLENT":
		f.write("EXCEL.NT")
	elif overall_status == "SUFFICIENT":
		f.write("SUFFICNT")
	else:
		f.write(overall_status)
	f.close()
