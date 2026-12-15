import csv
from datetime import datetime, date, timedelta
import matplotlib.pyplot as plt
fig, ax = plt.subplots()

# Date,EC 95th,EC 90th,EC Status,IE 95th,IE 90th,IE Status,Overall Status
# 2026-01-09,6,4,EXCELLENT,1,1,EXCELLENT,EXCELLENT

count = 0
ignore_header = 1
table_length = 30 
future_records = 4

with open('status.csv', 'r') as csvfile:
	readCSV = csv.reader(csvfile, delimiter=',')
	maxrecs = sum(1 for _ in readCSV)

table_count = table_length-1
record_date = [date.today()] * (maxrecs-1) # -1 as ignore header row
ec_95th = [0] * (maxrecs-1)
ec_90th = [0] * (maxrecs-1)
ie_95th = [0] * (maxrecs-1)
ie_90th = [0] * (maxrecs-1)
ec_excellent = [500] * (maxrecs-1)
ec_good = [1000] * (maxrecs-1)
ec_moderate = [900] * (maxrecs-1)
ie_excellent = [200] * (maxrecs-1)
ie_good = [400] * (maxrecs-1)
ie_moderate = [330] * (maxrecs-1)

status_table = [["" for _ in range(4)] for _ in range(table_length)]

with open('status.csv', 'r') as csvfile:

	readCSV = csv.reader(csvfile, delimiter=',')
	for row in readCSV:
		if ignore_header == 0:
			record_date[count] = date.strptime(row[0],'%Y-%m-%d')
			ec_95th[count] = float(row[1])
			ec_90th[count] = float(row[2])
			ie_95th[count] = float(row[4])
			ie_90th[count] = float(row[5])
			if record_date[count] >= date.today() - timedelta(table_length):
				status_table[table_count][0] = date.strftime(record_date[count],"%d-%m-%y")
				status_table[table_count][1] = row[7]
				status_table[table_count][2] = row[3]
				status_table[table_count][3] = row[6]
				table_count = table_count - 1

			final_status = row[7]
			count = count + 1
		else:
			ignore_header = 0

ignore_header = 1
count=0
temp_date = date.today()
future_records = 4
status_future_table = [["" for _ in range(2)] for _ in range(future_records)]
status_future_table_full = [["" for _ in range(4)] for _ in range(future_records)]

with open('status_future.csv', 'r') as csvfile:
    readCSV = csv.reader(csvfile, delimiter=',')
    for row in readCSV:
        if ignore_header == 0:
            temp_date = date.strptime(row[0],'%Y-%m-%d')
            status_future_table[count][0] = date.strftime(temp_date,"%d-%m-%y")
            status_future_table[count][1] = row[7]
            status_future_table_full[count][0] = date.strftime(temp_date,"%d-%m-%y")
            status_future_table_full[count][1] = row[7]
            status_future_table_full[count][2] = row[3]
            status_future_table_full[count][3] = row[6]
            count = count + 1
        else:
            ignore_header = 0

plt.plot(record_date,ec_95th, 'b' , label = "Modelled values")
plt.plot(record_date,ec_excellent, 'g' , label = "Excellent/Good Threshold")
plt.plot(record_date,ec_good, 'y' , label = "Good/Moderate Threshold")

plt.xlabel('Date')
plt.ylabel('Colony forming units per 100ml')
plt.title('8 Day Rolling Model - Bathing Water Quality: e.Coli 95th Percentile')
plt.legend()
fig.autofmt_xdate()

plt.savefig('ecoli_95th')
plt.clf()

plt.plot(record_date,ec_90th, 'b' , label = "Modelled values")
plt.plot(record_date,ec_moderate, 'r' , label = "Moderate/Poor Threshold")

plt.xlabel('Date')
plt.ylabel('Colony forming units per 100ml')
plt.title('8 Day Rolling Model - Bathing Water Quality: e.Coli 90th percentile')
plt.legend()
fig.autofmt_xdate()

plt.savefig('ecoli_90th')
plt.clf()

plt.plot(record_date,ie_95th, 'b' , label = "Modelled values")
plt.plot(record_date,ie_excellent, 'g' , label = "Excellent/Good Threshold")
plt.plot(record_date,ie_good, 'y' , label = "Good/Moderate Threshold")

plt.xlabel('Date')
plt.ylabel('Colony forming units per 100ml')
plt.title('8 Day Rolling Model - Bathing Water Quality: Enterococcus 95th Percentile')
plt.legend()
fig.autofmt_xdate()

plt.savefig('ie_95th')
plt.clf()

plt.plot(record_date,ie_90th, 'b' , label = "Modelled values")
plt.plot(record_date,ie_moderate, 'r' , label = "Moderate/Poor Threshold")

plt.xlabel('Date')
plt.ylabel('Colony forming units per 100ml')
plt.title('8 Day Rolling Model - Bathing Water Quality: Enterococcus 90th Percentile')
plt.legend()
fig.autofmt_xdate()

plt.savefig('ie_90th')
plt.clf()

def generate_status_html(logo_url, top_announcement, latest_date, latest_status, intro_paragraphs, pre_graph_paragraphs, middle_paragraphs, end_paragraphs, image_paths, headers, future_headers, rows, future_rows):
    imgs = (image_paths + ["", "", "", ""])[:4]

    # Color mapping for table cells: (background_color, text_color)
    styles = {
        "EXCELLENT": ("#d4edda", "#155724"),     # Light green bg, dark green text
        "GOOD": ("#fff3cd", "#856404"),  # Light amber bg, dark amber text
        "MODERATE": ("#f8d7da", "#721c24"),      # Light red bg, dark red text
        "POOR": ("#f8d7da", "#721c24")      # Light red bg, dark red text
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
        f'    <p style="margin: 0 0 6px 0; font-size: 16px;">Estimated water quality on <strong>{latest_date}</strong>:</p>',
        f'    <p style="margin: 0; text-align: center; font-size: 40px; font-weight: bold; color: {status_text_color};">{status_clean}</p>',
        f'    <p style="margin: 0 0 6px 0; font-size: 16px;">Calculated daily using environmental data and calibrated with occassional physical water tests</p>',
        '  </div>',

        # 3. Add Existing Background Paragraphs
        '  <div style="margin-bottom: 24px; line-height: 1.6; font-size: 15px; text-align: left;">'
    ])


    for paragraph in intro_paragraphs:
        html.extend([
			f'    <p style="margin: 0 0 12px 0;">{paragraph}</p>'
        ])

    html.append('  </div>')

      # 5. Build the Future Status Table
    html.extend([
         '  <div style="margin-bottom: 24px; line-height: 1.6; font-size: 15px; text-align: left;">',
		f'    <p style="margin: 0 0 12px 0;">Predicted water quality based on forecast environmental data</p>',
        '  </div>'
    ])

    html.extend([
        '  <table style="border-collapse: collapse; width: 100%; text-align: center;">',
        '    <thead>',
        '      <tr style="background-color: #f2f2f2; font-weight: bold;">'
    ])

    for header in future_headers:
        html.append(f'        <th style="border: 2pt solid black; padding: 8px;">{header}</th>')
    
    html.extend(['      </tr>', '    </thead>', '    <tbody>'])

    for row in future_rows:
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

	# Add the pre-graph paragraph
    html.extend([
		'  <div style="margin-bottom: 24px; line-height: 1.6; font-size: 15px; text-align: left;">'
    ])

    for paragraph in pre_graph_paragraphs:
        html.append(f'    <p style="margin: 0 0 12px 0;">{paragraph}</p>')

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
         '  <div style="margin-bottom: 24px; line-height: 1.6; font-size: 15px; text-align: left;">',
		f'    <p style="margin: 0 0 12px 0;">Estimated water quality based on forecast environmental data</p>',
        '  </div>'
    ])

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
    "The UK system for bathing water quality is based on average results over four years, so whilst it gives an indication of whether the spot is normally in a suitable condition for bathing, it does not provide easily-accessible information on the current situation. The WET Project has modified this methodology using a rolling window of 8 days of modelled output to generate an contemporaneous quality estimate",
    "<br>A result of EXCELLENT suggests that Waterhead is safe to swim on the day modelled.",
    "A result of GOOD suggests that Waterhead is generally safe to swim on the day modelled, but caution would be advised for children, the elderly, or those with compromised health",
    "A result of MODERATE suggests that Waterhead is generally unsafe to swim on the day modelled, but could be safe for other water-users not immersed in the water",
    "A result of POOR suggests that Waterhead is unsafe for all water-users on the day modelled",
    "<br>By feeding in forecast weather data for today and the next three days, a prediction of the upcoming likely bathing water quality can be made, as shown below"
  ]

middle_text = [
	"The table below summarises the last 30 days of results from the model."
]

pre_graph_text = [
  "<br>The graphs below represent the model results for the last year based on the 2026 WET Project testing. Results are updated daily based on that rolling 8-day calculation."
]

end_text = [
	"<br> To contact the WET project please email : WET@aafaf.uk",
    "With grateful thanks to our funders - Lakes Parish Council and the Penny Conservation Charity"
]

images = [
	"ecoli_95th.png",
	"ie_95th.png",
	"ecoli_90th.png",
	"ie_90th.png"
]

table_headers = ["Date", "Overall Status", "e.Coli Status", "Enterococcus Status"]
table_future_headers = ["Date", "Predicted Water Quality"]


html_output = generate_status_html(
    wet_logo,
    announcement_text,
    latest_test_date,
    latest_test_result,
    intro_text,
    pre_graph_text,
	middle_text,
	end_text,
    images,
    table_headers,
    table_future_headers,
    status_table,
    status_future_table
)

# Save to an HTML file to view in your browser
with open("status_report.html", "w", encoding="utf-8") as file:
    file.write(html_output)

def generate_status_html_1(latest_date, latest_status):

    # Color mapping for table cells: (background_color, text_color)
    styles = {
        "EXCELLENT": ("#d4edda", "#155724"),     # Light green bg, dark green text
        "GOOD": ("#fff3cd", "#856404"),  # Light amber bg, dark amber text
        "MODERATE": ("#f8d7da", "#721c24"),      # Light red bg, dark red text
        "POOR": ("#f8d7da", "#721c24")      # Light red bg, dark red text
    }

    # Get text color for the programmable latest status line
    status_clean = str(latest_status).strip().upper()
    badge_bg, status_text_color = styles.get(status_clean, ("#ffffff", "#222222"))

    # 1. Start wrapper and add status
    html = [
        '<div style="font-family: Arial, sans-serif; max-width: 900px; margin: 0 auto; color: #222222;">',
        '  <div style="margin-bottom: 24px; line-height: 1.6; font-size: 15px; text-align: left;">'
    ]
   
    html.extend([
        f'    <p style="margin: 0 0 6px 0; font-size: 16px;">Estimated water quality on <strong>{latest_date}</strong>:</p>',
        f'    <p style="margin: 0; text-align: center; font-size: 40px; font-weight: bold; color: {status_text_color};">{status_clean}</p>',
        f'    <p style="margin: 0 0 6px 0; font-size: 16px;">Calculated daily using environmental data and calibrated with occassional physical water tests</p>',
        '  </div>',
        '</div>'
    ])

    return "\n".join(html)

html_output = generate_status_html_1(
    latest_test_date,
    latest_test_result,
)

# Save to an HTML file to view in your browser
with open("status_report_1.html", "w", encoding="utf-8") as file:
    file.write(html_output)

def generate_status_html_2(headers, rows, future_rows):
    # Color mapping for table cells: (background_color, text_color)
    styles = {
        "EXCELLENT": ("#d4edda", "#155724"),     # Light green bg, dark green text
        "GOOD": ("#fff3cd", "#856404"),  # Light amber bg, dark amber text
        "MODERATE": ("#f8d7da", "#721c24"),      # Light red bg, dark red text
        "POOR": ("#f8d7da", "#721c24")      # Light red bg, dark red text
    }

    # 1. Start wrapper 
    html = [
        '<div style="font-family: Arial, sans-serif; max-width: 900px; margin: 0 auto; color: #222222;">'
    ]

      # 5. Build the Future Status Table
    html.extend([
         '  <div style="margin-bottom: 24px; line-height: 1.6; font-size: 15px; text-align: left;">',
		f'    <p style="margin: 0 0 12px 0;">Predicted water quality based on forecast environmental data</p>',
        '  </div>'
    ])

    html.extend([
        '  <table style="border-collapse: collapse; width: 100%; text-align: center;">',
        '    <thead>',
        '      <tr style="background-color: #f2f2f2; font-weight: bold;">'
    ])

    for header in headers:
        html.append(f'        <th style="border: 2pt solid black; padding: 8px;">{header}</th>')
    
    html.extend(['      </tr>', '    </thead>', '    <tbody>'])

    for row in future_rows:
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

    # 5. Build the Status Table
    html.extend([
        '  <div style="margin-bottom: 24px; line-height: 1.6; font-size: 15px; text-align: left;">',
		f'    <p style="margin: 0 0 12px 0;">Estimated water quality based on forecast environmental data</p>',
        '  </div>'
    ])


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
    html.extend([
        '</div>'
    ])

    return "\n".join(html)

html_output = generate_status_html_2(
    table_headers,
    status_table,
    status_future_table_full
)

# Save to an HTML file to view in your browser
with open("status_report_2.html", "w", encoding="utf-8") as file:
    file.write(html_output)


def generate_status_html_3(headers, future_rows):
    # Color mapping for table cells: (background_color, text_color)
    styles = {
        "EXCELLENT": ("#d4edda", "#155724"),     # Light green bg, dark green text
        "GOOD": ("#fff3cd", "#856404"),  # Light amber bg, dark amber text
        "MODERATE": ("#f8d7da", "#721c24"),      # Light red bg, dark red text
        "POOR": ("#f8d7da", "#721c24")      # Light red bg, dark red text
    }
    # 1. Start wrapper 
    html = [
        '<div style="font-family: Arial, sans-serif; max-width: 900px; margin: 0 auto; color: #222222;">'
    ]

      # 5. Build the Future Status Table
    html.extend([
        '  <table style="border-collapse: collapse; width: 100%; text-align: center;">',
        '    <thead>',
        '      <tr style="background-color: #f2f2f2; font-weight: bold;">'
    ])

    for header in headers:
        html.append(f'        <th style="border: 2pt solid black; padding: 8px;">{header}</th>')
    
    html.extend(['      </tr>', '    </thead>', '    <tbody>'])

    for row in future_rows:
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

    html.extend([
         '</div>'
    ])

    return "\n".join(html)
 
html_output = generate_status_html_3(
table_future_headers,
status_future_table
)

# Save to an HTML file to view in your browser
with open("status_report_3.html", "w", encoding="utf-8") as file:
    file.write(html_output)

