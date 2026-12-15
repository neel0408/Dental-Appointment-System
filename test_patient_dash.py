import urllib.request, urllib.parse, http.cookiejar, re

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

html = opener.open('http://127.0.0.1:8000/login/').read().decode('utf-8')
match = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html)
token = match.group(1)

data = urllib.parse.urlencode({
    'username': 'patient',
    'password': 'PatientPass123!',
    'csrfmiddlewaretoken': token
}).encode('utf-8')

opener.open('http://127.0.0.1:8000/login/', data)
dash = opener.open('http://127.0.0.1:8000/dashboard/patient/')
print("PATIENT DASHBOARD HTTP STATUS CODE:", dash.getcode())
print("HTML RESPONSE LENGTH:", len(dash.read()))
