# Horde License Server — Free Cloud Deploy

Repo already pushed: https://github.com/Kesariya1/horde-license (private)
Isse buyers ke phone server se connect honge; tu kahin se bhi revoke / extend
/ expire control karega. Sab free. Sirf 1 account (Render) banana hai — wahi
ek step hai jo main tere liye nahi kar sakta (signup/verify).

===================================================================
EASIEST — Render Blueprint (1 account, ~5 min, mostly clicks)
===================================================================
Blueprint apne aap free Postgres bhi bana ke jod dega (data persistent).

1. https://render.com -> "Get Started" -> **Sign in with GitHub**
   (tera GitHub already logged in hai, bas authorize karna hai).

2. Dashboard -> "New +" -> **Blueprint**.
   -> apna repo **Kesariya1/horde-license** select karo -> "Connect".
   Render render.yaml padh lega: ek web service + ek free Postgres.

3. Deploy se pehle ek secret maangega: **LIC_ADMIN_TOKEN**.
   Isme ye value daalo (apne Mac pe ye command chala ke copy karo):
       cat ~/LocSetter/server/admin_token.txt
   (Yahi token Mac admin tool bhi use karta hai — match hona zaroori hai.)

4. "Apply" / "Create" -> 2-3 min deploy.

5. Web service ka URL milega, jaise:
       https://horde-license.onrender.com
   Browser me test:  <URL>/v1/ping
   -> {"ok": true, "pg": true, ...}   ("pg": true = Postgres laga, sahi.)

6. Wo URL mujhe de do -> main app me daal ke FINAL Horde.ipa bana dunga.

Note: Render free web service 15 min idle pe sleep hota hai (pehla request
~30-60s). App isko handle karta hai (cached expiry). Free Postgres ~30 din
baad renew maangta hai (email aata hai). Always-on chahiye -> paid $7/mo.

===================================================================
Roz ka admin kaam (apne Mac se)
===================================================================
    cd ~/LocSetter/server
    export SERVER_URL="https://horde-license.onrender.com"   # apna URL
    export ADMIN_TOKEN="$(cat admin_token.txt)"

    ./licadmin.sh issue  "LS-XXXX-XXXX-XXXX-XXXX" "Rahul iPhone" 30   # 30-din key
    ./licadmin.sh extend "LS-XXXX-XXXX-XXXX-XXXX" 30                  # paisa aaya -> +30 din
    ./licadmin.sh revoke "LS-XXXX-XXXX-XXXX-XXXX"                     # turant band
    ./licadmin.sh reactivate "LS-XXXX-XXXX-XXXX-XXXX"                 # dobara chalu
    ./licadmin.sh list                                               # sabka status + days_left
