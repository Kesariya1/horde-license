# Horde License Server — Free Cloud Deploy (Render + Neon)

Isse buyers ke phone server se connect honge aur tu kahin se bhi
revoke / extend / expire control kar payega. Dono free hain.

## 0) Pehle apna admin token note karo
Ye wahi token hai jo Mac pe keys issue karte waqt use hota hai.
Isi ko cloud pe bhi daalna hai (match hona zaroori hai):

    cat ~/LocSetter/server/admin_token.txt

Is value ko copy kar lo (Step 3 me chahiye).

## 1) Free Postgres (Neon) — taaki data redeploy pe na ude
1. https://neon.tech -> free sign up (GitHub se login easy).
2. "Create project" -> region apne paas wala.
3. Dashboard me "Connection string" copy karo. Ye aisa dikhega:
   postgresql://user:pass@ep-xxxx.aws.neon.tech/neondb?sslmode=require
   (Pooled connection chalega. sslmode=require rehne do.)
   -> Ye tera DATABASE_URL hai.

## 2) Code GitHub pe daalo (secrets ke bina)
`.gitignore` already admin_token.txt aur *.db ko chhod deta hai.

    cd ~/LocSetter/server
    git init
    git add licserver.py requirements.txt Procfile runtime.txt render.yaml .gitignore DEPLOY.md
    git commit -m "Horde license server"
    # phir GitHub pe ek repo bana ke:
    git remote add origin https://github.com/<tera-user>/horde-license.git
    git push -u origin main

## 3) Render pe deploy
1. https://render.com -> free sign up -> "New +" -> "Web Service".
2. Apna GitHub repo connect karo.
3. Settings auto aa jayengi (render.yaml se). Agar manually:
   - Runtime: Python
   - Build Command:  pip install -r requirements.txt
   - Start Command:  python licserver.py
   - Plan: Free
4. "Environment" me 2 variables add karo:
   - LIC_ADMIN_TOKEN = (Step 0 wala token)
   - DATABASE_URL    = (Step 1 wala Neon URL)
   (LIC_DEFAULT_DAYS = 30 optional; default waise bhi 30 hai.)
5. "Create Web Service" -> deploy hone do (2-3 min).
6. Upar URL milega, jaise:  https://horde-license.onrender.com
   Test karo browser me:  https://horde-license.onrender.com/v1/ping
   -> {"ok": true, "pg": true, ...}   ("pg": true matlab Postgres laga, sahi.)

## 4) Mujhe URL dedo
Us https URL ko app me daal ke final Horde.ipa main bana dunga
(abhi app 127.0.0.1 pe set hai).

## 5) Roz ka admin kaam (apne Mac se)
    cd ~/LocSetter/server
    export SERVER_URL="https://horde-license.onrender.com"
    export ADMIN_TOKEN="$(cat admin_token.txt)"

    ./licadmin.sh issue  "LS-XXXX-XXXX-XXXX-XXXX" "Rahul iPhone" 30   # 30-din key
    ./licadmin.sh extend "LS-XXXX-XXXX-XXXX-XXXX" 30                  # paisa aaya -> +30 din
    ./licadmin.sh revoke "LS-XXXX-XXXX-XXXX-XXXX"                     # turant band
    ./licadmin.sh reactivate "LS-XXXX-XXXX-XXXX-XXXX"                 # dobara chalu
    ./licadmin.sh list                                               # sabka status + days_left

## Note (Render free tier)
15 min tak koi request na aaye to service "sleep" ho jati hai; agle
request pe ~30-60 sec wake-up lagta hai. App isko handle karta hai
(cached expiry + grace), to buyer ko dikkat nahi hogi. Hamesha-on
chahiye to baad me paid plan ($7/mo) ya VPS pe shift ho sakte hain.
