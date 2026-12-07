import csv
from datetime import datetime, date, timedelta
import matplotlib.pyplot as plt
fig, ax = plt.subplots()

#Date,EC Mean,EC Mean Status,EC STV,EC STV Status,IE Mean,IE Mean Status,IE STV,IE STV Status,Overall Status
#2026-01-09,1.66 ,PASS,4.43,PASS,2.22 ,PASS,7.9,PASS,PASS

count = 0
table_count = 0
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
table_length = 30 

status_table = [["" for _ in range(6)] for _ in range(table_length+1)]

with open('status.csv', 'r') as csvfile:

	readCSV = csv.reader(csvfile, delimiter=',')
	for row in readCSV:
		if ignore_header == 0:
			record_date[count] = date.strptime(row[0],'%Y-%m-%d')
			ec_mean[count] = float(row[1])
			ec_stv[count] = float(row[3])
			ie_mean[count] = float(row[5])
			ie_stv[count] = float(row[7])
			if record_date[count] >= date.today() - timedelta(table_length):
				status_table[table_count][0] = date.strftime(record_date[count],"%d-%m-%y")
				status_table[table_count][1] = row[9]
				status_table[table_count][2] = row[2]
				status_table[table_count][3] = row[4]
				status_table[table_count][4] = row[6]
				status_table[table_count][5] = row[8]
				table_count = table_count + 1

			final_status = row[9]
			count = count + 1
		else:
			ignore_header = 0

plt.plot(record_date,ec_mean, 'b' , label = "Modelled values")
plt.plot(record_date,ec_mean_caution, 'y' , label = "Caution Threshold")
plt.plot(record_date,ec_mean_fail, 'r' , label = "Fail Threshold")

plt.xlabel('Date')
plt.ylabel('Colony forming units per 100ml')
plt.title('8 Day Rolling Model - Bathing Water Quality: e.Coli Mean')
plt.legend()
fig.autofmt_xdate()

plt.savefig('ecoli_mean')
plt.clf()

plt.plot(record_date,ec_stv, 'b' , label = "Modelled values")
plt.plot(record_date,ec_stv_caution, 'y' , label = "Caution Threshold")
plt.plot(record_date,ec_stv_fail, 'r' , label = "Fail Threshold")

plt.xlabel('Date')
plt.ylabel('Colony forming units per 100ml')
plt.title('8 Day Rolling Model - Bathing Water Quality: e.Coli STV-90')
plt.legend()
fig.autofmt_xdate()

plt.savefig('ecoli_stv')
plt.clf()

plt.plot(record_date,ie_mean, 'b' , label = "Modelled values")
plt.plot(record_date,ie_mean_caution, 'y' , label = "Caution Threshold")
plt.plot(record_date,ie_mean_fail, 'r' , label = "Fail Threshold")

plt.xlabel('Date')
plt.ylabel('Colony forming units per 100ml')
plt.title('8 Day Rolling Model - Bathing Water Quality: Enterococcus Mean')
plt.legend()
fig.autofmt_xdate()

plt.savefig('ie_mean')
plt.clf()

plt.plot(record_date,ie_stv, 'b' , label = "Modelled values")
plt.plot(record_date,ie_stv_caution, 'y' , label = "Caution Threshold")
plt.plot(record_date,ie_stv_fail, 'r' , label = "Fail Threshold")

plt.xlabel('Date')
plt.ylabel('Colony forming units per 100ml')
plt.title('8 Day Rolling Model - Bathing Water Quality: Enterococcus STV-90')
plt.legend()
fig.autofmt_xdate()

plt.savefig('ie_stv')
plt.clf()

def generate_status_html(image_paths, headers, rows):
    # Color mapping: (background_color, text_color)

    imgs = (image_paths + ["", "", "", ""])[:4]

    # 1. Build the 2x2 Image Grid using a borderless layout table
    html = [
        '<div style="font-family: Arial, sans-serif; max-width: 900px; margin: 0 auto;">',
        '  <table style="width: 100%; border-collapse: collapse; margin-bottom: 20px;">',
        '    <tr>',
        f'      <td style="width: 50%; padding: 8px; text-align: center;"><img src="{imgs[0]}" alt="Image 1" style="max-width: 100%; height: auto; display: block; margin: 0 auto;"></td>',
        f'      <td style="width: 50%; padding: 8px; text-align: center;"><img src="{imgs[1]}" alt="Image 2" style="max-width: 100%; height: auto; display: block; margin: 0 auto;"></td>',
        '    </tr>',
        '    <tr>',
        f'      <td style="width: 50%; padding: 8px; text-align: center;"><img src="{imgs[2]}" alt="Image 3" style="max-width: 100%; height: auto; display: block; margin: 0 auto;"></td>',
        f'      <td style="width: 50%; padding: 8px; text-align: center;"><img src="{imgs[3]}" alt="Image 4" style="max-width: 100%; height: auto; display: block; margin: 0 auto;"></td>',
        '    </tr>',
        '  </table>'
    ]

    # 2. Color mapping for the status table
    styles = {
        "PASS": ("#d4edda", "#155724"),     # Light green bg, dark green text
        "CAUTION": ("#fff3cd", "#856404"),  # Light amber bg, dark amber text
        "FAIL": ("#f8d7da", "#721c24")      # Light red bg, dark red text
    }

    # 3. Build the Status Table
    html.extend([
        '  <table style="border-collapse: collapse; width: 100%; text-align: center;">',
        '    <thead>',
        '      <tr style="background-color: #f2f2f2; font-weight: bold;">'
    ])

    # Add header cells
    # Add header cells
    for header in headers:
        html.append(f'      <th style="border: 2pt solid black; padding: 8px;">{header}</th>')
    
    html.extend(['    </tr>', '  </thead>', '  <tbody>'])

    # Add data rows
    for row in rows:
        html.append('    <tr>')
        for index, cell in enumerate(row):
            value = str(cell).strip().upper()
            
            # Apply status colours to columns 2-6 (index > 0)
            if index > 0 and value in styles:
                bg_color, text_color = styles[value]
                cell_style = (
                    f"border: 2pt solid black; padding: 8px; font-weight: bold; "
                    f"background-color: {bg_color}; color: {text_color};"
                )
            else:
                # Default styling for the Date column or unexpected text
                cell_style = "border: 2pt solid black; padding: 8px;"
                
            html.append(f'      <td style="{cell_style}">{cell}</td>')
        html.append('    </tr>')

    html.extend(['  </tbody>', '</table>'])
    return "\n".join(html)

# Set up files
images = [
	"ecoli_mean.png",
	"ie_mean.png",
	"ecoli_stv.png",
	"ie_stv.png"
]

table_headers = ["Date", "Weekly Status", "e.Coli Mean", "e.Coli STV-90", "Enterococcus Mean", "Enterococcus STV-90"]

html_output = generate_status_html(images, table_headers, status_table)

# Save to an HTML file to view in your browser
with open("status_report.html", "w", encoding="utf-8") as file:
    file.write(html_output)

