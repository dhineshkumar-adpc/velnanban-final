# வேல் நண்பன் (Vel Nanban)

Nifty 50 / Sensex 5 நிமிட signal-களை casual தமிழில் சொல்லும் desktop நண்பன்.
**Order போடாது. லாபம் உறுதி இல்லை. Data (Yahoo Finance) தாமதமாகலாம்.**

## GitHub-ல் exe / installer உருவாக்க
1. github.com-ல் புது repository (Private) உருவாக்கு.
2. இந்த folder-ல் உள்ள எல்லாவற்றையும் upload செய் (`.github` folder உட்பட).
3. **Actions** tab → *Build Windows app* → முடிந்ததும் **Artifacts** → `VelNanban-Setup` download.
4. Zip-ஐ திறந்து `VelNanban-Setup.exe` run செய். Python தனியாக வேண்டாம்; WebView2 இல்லை என்றால் installer போடும்.

## Python-ல் நேரடியாக ஓட்ட
Python 3.12 install செய்து `run.bat` double click. சோதனைக்கு: `run.bat --demo`

## Windows SmartScreen / Defender
இந்த exe code-signed அல்ல, எனவே "Unknown publisher" எச்சரிக்கை வரலாம். அதை முழுவதும் தவிர்க்க
code signing certificate வாங்கி sign செய்ய வேண்டும். Defender-ஐ off செய்ய வேண்டாம்.
Defender ஒரு file-ஐ தடுத்தால் Microsoft-க்கு false positive ஆக submit செய்யலாம்.

## Signal விதி (5 நிமிடம்)
- கட்டாயம்: விலை 50 MA-க்கு சரியான பக்கம் + Parabolic SAR அதே பக்கம்.
- 6 check-ல் (Supertrend, Heikin-Ashi, 50 MA, RSI 50, SAR, HH/HL) குறைந்தது 4.
- தூண்டுதல் ஏதாவது ஒன்று: Scalp (HA+MA+RSI+SAR), Breakout candle, Price Action (3-touch S/R + rejection, அல்லது break & retest).
- RR 1:2. SAR திரும்பினால் exit. Trade எண்ணிக்கை வரம்பு இல்லை; 2 ஸ்டாப் லாஸ்-க்கு பிறகு எச்சரிக்கை.

## AppLock
வலது பக்கம் AppLock-ல் password போட்டு Enable. Recovery code ஒரு தடவை மட்டும் காட்டும் — எழுதி வை.
Password type செய்ததும் தானாக திறக்கும். Window மூடினால் / app திறக்கும்போது lock. Lock-ல் இருக்கும்போதும் pet signal சொல்லும்.
Password, code இரண்டும் மறந்தால்: app மூடி `%APPDATA%\\VelNanban\\config.json`-ல் `"lock"`-ஐ `null` ஆக்கு.
இது screen lock மட்டும்; PC-ஐ பயன்படுத்த முடிந்தவரிடமிருந்து முழு பாதுகாப்பு அல்ல.

## Stock சேர்க்க
இடது பக்கம் symbol (RELIANCE, TCS) type செய்து + Add. அதிகபட்சம் 8. Stock data Yahoo மட்டும் (delay).

## Auto run
App-ல் வலது பக்கம் App, Pet என்று தனித்தனி on/off switch.

## மாற்றிக்கொள்ள
- பெயர்: `%APPDATA%\VelNanban\config.json`
- முருகன் படம்: `ui/assets/murugan.png` (உங்களுக்கு பயன்படுத்த உரிமை உள்ள படம்), பிறகு மறுபடி build செய்.

## பயன்பாடு
- 9:00 திற. 9:12-க்கு pre-open விலையை type செய். 9:15-ல் ஓப்பன் bias சொல்லும். 9:30 முதல் signal.
- Window-ஐ மூடினால் pet வெளியே வரும். முழுவதும் மூட: tray icon → முழுவதும் மூடு.
- 3 நிமிடம் keyboard/mouse தொடவில்லை என்றால், முக்கிய signal வரும்போது சத்தமாக கூப்பிடும்.

## Free live data (Angel One)
smartapi.angelone.in-ல் app உருவாக்கி, `%APPDATA%\VelNanban\angel.json`-ல் api_key, client_code, mpin, totp_secret நிரப்பி app-ஐ மறுபடி திற. இந்த file-ஐ யாருக்கும் அனுப்பாதே.
