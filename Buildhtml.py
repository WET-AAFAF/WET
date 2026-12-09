import csv
from datetime import datetime, date, timedelta
import matplotlib.pyplot as plt
fig, ax = plt.subplots()

#Date,EC Mean,EC Mean Status,EC STV,EC STV Status,IE Mean,IE Mean Status,IE STV,IE STV Status,Overall Status
#2026-01-09,1.66 ,PASS,4.43,PASS,2.22 ,PASS,7.9,PASS,PASS

count = 0
table_count = 0
ignore_header = 1
table_length = 30 

with open('status.csv', 'r') as csvfile:
	readCSV = csv.reader(csvfile, delimiter=',')
	maxrecs = sum(1 for _ in readCSV)

record_date = [date.today()] * (maxrecs-1)
ec_mean = [0] * (maxrecs-1)
ec_stv = [0] * (maxrecs-1)
ie_mean = [0] * (maxrecs-1)
ie_stv = [0] * (maxrecs-1)
ec_mean_caution = [100] * (maxrecs-1)
ec_mean_fail = [126] * (maxrecs-1)
ec_stv_caution = [320] * (maxrecs-1)
ec_stv_fail = [410] * (maxrecs-1)
ie_mean_caution = [30] * (maxrecs-1)
ie_mean_fail = [35] * (maxrecs-1)
ie_stv_caution = [110] * (maxrecs-1)
ie_stv_fail = [130] * (maxrecs-1)

status_table = [["" for _ in range(6)] for _ in range(table_length)]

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

def generate_status_html(logo_url, top_announcement, latest_date, latest_status, intro_paragraphs, middle_paragraphs, end_paragraphs, image_paths, headers, rows):
    imgs = (image_paths + ["", "", "", ""])[:4]

    # Color mapping for table cells: (background_color, text_color)
    styles = {
        "PASS": ("#d4edda", "#155724"),     # Light green bg, dark green text
        "CAUTION": ("#fff3cd", "#856404"),  # Light amber bg, dark amber text
        "FAIL": ("#f8d7da", "#721c24")      # Light red bg, dark red text
    }

    # Get text color for the programmable latest status line
    status_clean = str(latest_status).strip().upper()
    badge_bg, status_text_color = styles.get(status_clean, ("#ffffff", "#222222"))

    # 1. Start wrapper and add Centered Logo
    html = [
        '<div style="font-family: Arial, sans-serif; max-width: 900px; margin: 0 auto; color: #222222;">',
        '  <div style="text-align: center; margin-bottom: 24px;">',
        f'    <img src="{logo_url}" alt="WET - Waterhead E.coli Testing Logo" style="max-width: 240px; width: 100%; height: auto; display: inline-block;">',
        '  </div>',

        # 2. Add Top Announcement & Programmable Latest Result directly below the logo
        '  <div style="margin-bottom: 24px; line-height: 1.6; font-size: 15px; text-align: left;">'
    ]

    for paragraph in top_announcement:
        html.extend([
			f'    <p style="margin: 0 0 14px 0;">{paragraph}</p>',
        ])
    
    html.extend([
        f'    <p style="margin: 0 0 6px 0; font-size: 16px;">On <strong>{latest_date}</strong> the result of the water quality test was:</p>',
        f'    <p style="margin: 0; text-align: center; font-size: 40px; font-weight: bold; color: {status_text_color};">{status_clean}</p>',
        '  </div>',

        # 3. Add Existing Background Paragraphs
        '  <div style="margin-bottom: 24px; line-height: 1.6; font-size: 15px; text-align: left;">'
    ])


    for paragraph in intro_paragraphs:
        html.extend([
			f'    <p style="margin: 0 0 12px 0;">{paragraph}</p>'
        ])

    html.append('  </div>')

    # 4. Build the 2x2 Image Grid
    html.extend([
        '  <table style="width: 100%; border-collapse: collapse; margin-bottom: 24px;">',
        '    <tr>',
        f'      <td style="width: 50%; padding: 8px; text-align: center;"><img src="{imgs[0]}" alt="Graph 1" style="max-width: 100%; height: auto; display: block; margin: 0 auto;"></td>',
        f'      <td style="width: 50%; padding: 8px; text-align: center;"><img src="{imgs[1]}" alt="Graph 2" style="max-width: 100%; height: auto; display: block; margin: 0 auto;"></td>',
        '    </tr>',
        '    <tr>',
        f'      <td style="width: 50%; padding: 8px; text-align: center;"><img src="{imgs[2]}" alt="Graph 3" style="max-width: 100%; height: auto; display: block; margin: 0 auto;"></td>',
        f'      <td style="width: 50%; padding: 8px; text-align: center;"><img src="{imgs[3]}" alt="Graph 4" style="max-width: 100%; height: auto; display: block; margin: 0 auto;"></td>',
        '    </tr>',
        '  </table>'
    ])

	# Add the middle paragraph
    html.extend([
		'  <div style="margin-bottom: 24px; line-height: 1.6; font-size: 15px; text-align: left;">'
    ])

    for paragraph in middle_paragraphs:
        html.append(f'    <p style="margin: 0 0 12px 0;">{paragraph}</p>')

    html.append('  </div>')


    # 5. Build the Status Table
    html.extend([
        '  <table style="border-collapse: collapse; width: 100%; text-align: center;">',
        '    <thead>',
        '      <tr style="background-color: #f2f2f2; font-weight: bold;">'
    ])

    for header in headers:
        html.append(f'        <th style="border: 2pt solid black; padding: 8px;">{header}</th>')
    
    html.extend(['      </tr>', '    </thead>', '    <tbody>'])

    for row in rows:
        html.append('      <tr>')
        for index, cell in enumerate(row):
            value = str(cell).strip().upper()
            
            if index > 0 and value in styles:
                bg_color, text_color = styles[value]
                cell_style = (
                    f"border: 2pt solid black; padding: 8px; font-weight: bold; "
                    f"background-color: {bg_color}; color: {text_color};"
                )
            else:
                cell_style = "border: 2pt solid black; padding: 8px;"
                
            html.append(f'        <td style="{cell_style}">{cell}</td>')
        html.append('      </tr>')

    html.extend([
        '    </tbody>',
        '  </table>',
    ])

	# Add the end paragraph
    html.extend([
		'  <div style="margin-bottom: 24px; line-height: 1.6; font-size: 15px; text-align: left;">'
    ])

    for paragraph in end_paragraphs:
        html.append(f'    <p style="margin: 0 0 12px 0;">{paragraph}</p>')

    html.extend([
        '  </div>',
        '</div>'
    ])


    return "\n".join(html)
 
# Set up files
wet_logo = "https://aafaf.uk/wp-content/uploads/2026/02/Wet_transparent-logo-smaller.png"

announcement_text = [
    "For a second year, Lakes Parish Council and AAFAF have teamed up to monitor water quality at Waterhead. Waterhead, near Ambleside, is on the shore of Windermere and is a place where residents, visitors, and their dogs regularly access the lake.",
	"From before Easter until the end of October half term, lake water was collected from the end of the public pier at Waterhead and sent away to be professionally tested at Simplex labs to accurately measure the amount of <em>E. coli</em> and Intestinal Enterococci bacteria present.",
	"The results were posted here and on noticeboards at Waterhead.",
	"Based on those results, a model was developed to estimate the levels of both bacteria in the water at Waterhead from environmental readings such as rainfall and sunshine together withe storm overflow information",
	"This webpage shows the output of that model, which will be backed up by weekly physical measurements between Easter and October"
]

# Programmable fields for the latest weekly update:
latest_test_date = date.strftime(date.today()-timedelta(1), "%A, %d %B %Y")
latest_test_result = final_status  # Change to "PASS", "CAUTION", or "FAIL"

intro_text = [
    "Waterhead is not currently designated as a bathing water site, and there is no designated bathing water anywhere in the northern basin of the lake, so the Environment Agency do not routinely test the quality of the water here. However, the area of the lake close to Waterhead is used for many water activities.",
    "The WET Project was therefore set up by local volunteers to provide information to water users.",
    "The UK system for bathing water quality is based on average results over four years, so whilst it gives an indication of whether the spot is normally in a suitable condition for bathing, it does not provide easily-accessible information on the current situation. The WET Project has therefore adopted the US methodology, which uses tests from the most recent 30 days and provides a simple weekly PASS, CAUTION, or FAIL.",
    "The graphs below represent the model results based on the 2026 WET Project testing. The test window has been updated from the US methodology to use the most recent 8 days. Results are updated daily based on that rolling 8-day calculation."
]

middle_text = [
	"The table below summarises the last 30 days of PASS / CAUTION / FAIL results from the model."
]

end_text = [
	"<br> To contact the WET project please email : WET@aafaf.uk",
    "With grateful thanks to our funders - Lakes Parish Council and the Penny Conservation Charity"
]

images = [
	"ecoli_mean.png",
	"ie_mean.png",
	"ecoli_stv.png",
	"ie_stv.png"
]

table_headers = ["Date", "Weekly Status", "e.Coli Mean", "e.Coli STV-90", "Enterococcus Mean", "Enterococcus STV-90"]

html_output = generate_status_html(
    wet_logo,
    announcement_text,
    latest_test_date,
    latest_test_result,
    intro_text,
	middle_text,
	end_text,
    images,
    table_headers,
    status_table
)

# Save to an HTML file to view in your browser
with open("status_report.html", "w", encoding="utf-8") as file:
    file.write(html_output)

