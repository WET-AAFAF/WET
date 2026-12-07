import csv
from datetime import datetime, date, timedelta
import matplotlib.pyplot as plt
from tabulate import tabulate
fig, ax = plt.subplots()

#Date,EC Mean,EC Mean Status,EC STV,EC STV Status,IE Mean,IE Mean Status,IE STV,IE STV Status,Overall Status
#2026-01-09,1.66 ,PASS,4.43,PASS,2.22 ,PASS,7.9,PASS,PASS

count = 0
ignore_header = 1
maxrecs = 1000
record_date = [date.today()] * maxrecs
ec_mean = [0] * maxrecs
ec_stv = [0] * maxrecs
ie_mean = [0] * maxrecs
ie_stv = [0] * maxrecs
ec_mean_caution = [100] * maxrecs
ec_mean_fail = [126] * maxrecs
ec_stv_caution = [320] * maxrecs
ec_stv_fail = [410] * maxrecs
ie_mean_caution = [30] * maxrecs
ie_mean_fail = [35] * maxrecs
ie_stv_caution = [110] * maxrecs
ie_stv_fail = [130] * maxrecs

status_table = [["" for _ in range(6)] for _ in range(maxrecs)]

with open('status.csv', 'r') as csvfile:

	readCSV = csv.reader(csvfile, delimiter=',')
	for row in readCSV:
		if ignore_header == 0:
			record_date[count] = date.strptime(row[0],'%d/%m/%Y')
			status_table[count][0] = row[0]
			ec_mean[count] = float(row[1])
			status_table[count][1] = row[2]
			ec_stv[count] = float(row[3])
			status_table[count][2] = row[4]
			ie_mean[count] = float(row[5])
			status_table[count][3] = row[6]
			ie_stv[count] = float(row[7])
			status_table[count][4] = row[8]
			status_table[count][5] = row[9]
			final_status = row[9]
			count = count + 1
		else:
			ignore_header = 0

plt.plot(record_date,ec_mean, 'b' , label = "Modelled e.coli Mean")
plt.plot(record_date,ec_mean_caution, 'y' , label = "Caution Limit")
plt.plot(record_date,ec_mean_fail, 'r' , label = "Fail Limit")

plt.xlabel('Date')
plt.ylabel('e.Coli 8day mean')
plt.title('e.Coli Mean')
plt.legend()
fig.autofmt_xdate()

plt.savefig('ecoli_mean')
plt.clf()

plt.plot(record_date,ec_stv, 'b' , label = "Modelled e.coli Mean")
plt.plot(record_date,ec_stv_caution, 'y' , label = "Caution Limit")
plt.plot(record_date,ec_stv_fail, 'r' , label = "Fail Limit")

plt.xlabel('Date')
plt.ylabel('e.Coli 8day STV')
plt.title('e.Coli STV')
plt.legend()
fig.autofmt_xdate()

plt.savefig('ecoli_stv')
plt.clf()

plt.plot(record_date,ie_mean, 'b' , label = "Modelled IE Mean")
plt.plot(record_date,ie_mean_caution, 'y' , label = "Caution Limit")
plt.plot(record_date,ie_mean_fail, 'r' , label = "Fail Limit")

plt.xlabel('Date')
plt.ylabel('Enterococcus 8day mean')
plt.title('Enterococcus Mean')
plt.legend()
fig.autofmt_xdate()

plt.savefig('ie_mean')
plt.clf()

plt.plot(record_date,ie_stv, 'b' , label = "Modelled IE Mean")
plt.plot(record_date,ie_stv_caution, 'y' , label = "Caution Limit")
plt.plot(record_date,ie_stv_fail, 'r' , label = "Fail Limit")

plt.xlabel('Date')
plt.ylabel('Enterococcus 8day STV')
plt.title('Enterococcus STV')
plt.legend()
fig.autofmt_xdate()

plt.savefig('ie_stv')
plt.clf()

print_table = [["" for _ in range(6)] for _ in range(30)]
for i in range (0,30):
	for j in range (0,6):
		print_table[i][j] = status_table[count-30+i][j]

with open("status.html","w") as f:
	f.write(tabulate(print_table,tablefmt='html'))
