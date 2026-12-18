"""Builds the 8-page AppQuest proposal PDF. Run from the repo root:
   uv run --no-project --with pymupdf --with pillow python docs/proposal/make_proposal.py
Writes handoff/FOUR04_Ashwas_Proposal_v2.pdf (git-ignored). Uses Windows fonts (Arial, Georgia, Consolas)."""
import pymupdf as f,io
from pathlib import Path
from PIL import Image
doc=f.open()
out=Path('handoff/FOUR04_Ashwas_Proposal_v2.pdf')
tmp=Path('handoff')
ink='0D1916'; paper='F6F4EB'; lime='CEFB62'; green='15604B'
def col(h):return tuple(bytes.fromhex(h)[i]/255 for i in range(3))
fonts={k:f.Font(fontfile='C:/Windows/Fonts/'+v+'.ttf') for k,v in [('A','arial'),('B','arialbd'),('I','georgiai'),('M','consola')]}
def box(x,y,w,h,b):
 p.draw_rect(f.Rect(x,y,x+w,y+h),color=None,fill=col(b))
def txt(x,y,s,z=12,k='A',c=None,w=507):
 assert fonts[k].text_length(s,fontsize=z)<=w+1,(n,s,fonts[k].text_length(s,fontsize=z),w)
 p.insert_text((x,y),s,fontsize=z,fontname=k,color=col(c or fg))
def para(x,y,s,w=505,z=13,c=None,k='A'):
 line=''
 for word in s.split():
  a=(line+' '+word).strip()
  if fonts[k].text_length(a,fontsize=z)>w:
   txt(x,y,line,z,k,c,w); y+=z*1.42;line=word
  else:line=a
 txt(x,y,line,z,k,c,w)
 return y+z*1.42
def start(title,dark=False):
 global p,n,fg,bg,ac
 p=doc.new_page(width=595,height=842);n=len(doc)
 for k,v in fonts.items():p.insert_font(fontname=k,fontbuffer=v.buffer)
 fg,bg,ac=(paper,ink,lime) if dark else (ink,paper,green)
 box(0,0,595,842,bg)
 txt(44,42,'ASHWAS   /   FOUR04',11,'B')
 txt(328,42,title.upper(),10,'M',ac)
 box(44,56,507,.7,ac);box(44,790,507,.7,ac)
 txt(44,811,'APPQUEST 2.0     /     INTER-UNIVERSITY     /     AUST',9,'M',ac)
 txt(505,811,'0%d / 08'%n,10,'M')
def head(a,b):
 txt(44,111,a,33,'B');txt(44,151,b,33,'I',ac)
def block(y,t,s):
 txt(44,y,t,16,'B',ac);return para(44,y+24,s)
def shot(name,x,y,w,h,crop=None):
 im=Image.open('docs/screenshots/after/'+name+'-1440.png' if '.' not in name else name).convert('RGB')
 if crop:im=im.crop(crop)
 b=io.BytesIO();im.save(b,'JPEG',quality=93)
 p.insert_image(f.Rect(x,y,x+w,y+h),stream=b.getvalue())
def fit(path,x,y,w,h):
 im=Image.open(path).convert('RGB');r=min(w/im.width,h/im.height);W,H=im.width*r,im.height*r
 b=io.BytesIO();im.save(b,'JPEG',quality=93);p.insert_image(f.Rect(x,y,x+W,y+H),stream=b.getvalue())
def link(x,y,t,u):
 txt(x,y,t,12,'B',ac);p.insert_link({"kind":f.LINK_URI,"from":f.Rect(x,y-16,x+fonts['B'].text_length(t,fontsize=12),y+5),"uri":u})
repo='https://github.com/easteak00987/ashwas-health'
demo='https://ashwas.vercel.app/try'
start('01   /   Project & team',True)
txt(40,156,'Ashwas',88,'B');txt(44,203,'Reassurance, on any phone.',31,'I',lime)
para(44,256,'A village doctor texts a treatment plan. Ashwas checks it, routes uncertain cases to an MBBS doctor and follows up with the family by SMS.',485,17)
box(44,361,507,97,lime)
txt(60,388,'THEME 02    /    HUMAN POTENTIAL, HEALTH & SOCIETY',12,'M',ink)
txt(60,420,'04    Healthcare, MedTech & Longevity',20,'B',ink)
txt(60,442,'SDG 3   Good Health and Well-Being      /      SDG 10   Reduced Inequalities',11,'A',ink)
txt(44,514,'Team FOUR04',23,'B')
txt(44,541,'Ahsanullah University of Science and Technology (AUST)',14)
txt(44,565,'Inter-University Track   /   Bangladesh',12,'M',lime)
for i,s in enumerate(['Easteak Ahmed   /   Team lead','Rifa Rafia Tarin','Mirazum Munira Mahi','Naima Sultana']):
 txt(44+(i%2)*270,614+(i//2)*32,s,13,'B')
link(44,746,'Open the SMS simulator',demo);link(315,746,'Explore the source code',repo)
start('02   /   Executive summary')
head('One message connects','two moments of care.')
para(44,194,'At the counter, a village doctor needs a second look at a proposed treatment. At home, a family needs to know whether the patient could follow it. Ashwas keeps both conversations tied to the same case.',505,14)
shot('landing',44,278,507,285)
block(606,'Why the same case matters','A reviewer can see the original plan and send a correction back to the person who proposed it. With consent, the family can then follow the schedule and report problems without installing an app.')
para(44,719,'On 18 December 2026 one real case ran end to end on three Banglalink SIMs: check, consent, prescription, check-in and a RED family alert in 17 minutes.',500,13,ac,'B')
start('03   /   Problem statement')
head('What happens after','the patient goes home?')
para(44,196,'Consider a parent leaving a village pharmacy with two medicines for a child. The boxes carry different brand names. The active ingredient may be the same.',505,15)
block(316,'01    At the counter','A short visit leaves little time to compare brands, clarify a dose or reach a second clinician. A generic health tip cannot check what the provider actually intends to dispense.')
block(434,'02    At referral','A clinician reviewing the case later needs the original symptoms, the proposed treatment and a way to return a decision. A separate phone call can lose that context.')
block(551,'03    At home','A missed reply could mean a missed dose, a shared phone or a message that never arrived. Families need those situations distinguished before they decide whom to call.')
box(44,662,507,103,ink)
txt(60,688,'PILOT QUESTION',11,'M',lime)
para(60,714,'Can a simple text exchange help a reviewer catch a duplicate ingredient and still let the family follow up on a basic phone?',470,14,paper)
start('04   /   Proposed solution')
head('A second look','before dispensing.')
box(44,180,507,36,ink);txt(56,203,'purush 35 jor 2 din dibo napa 500 + ace 500   ->   AMBER: same medicine twice',11,'M',lime,490)
for i,(label,t,color) in enumerate([('GREEN','Plan matches the rules. The dose comes back confirmed.','CAEACB'),('AMBER','A doctor reviews first: wrong drug or dose, duplicates, pregnancy, infants.','FFE1A0'),('RED','Danger sign. Refer now with the nearest facility and 999; family alerted.','FFC7B7')]):
 y=226+i*36;box(44,y,80,30,color);txt(52,y+20,label,12,'B',ink);txt(134,y+20,t,10.5,'A',None,415)
txt(44,358,'Everything around the verdict',17,'B',ac)
items=[('Kemon Achen','Consent by code, reminders at each dose time, 1/2/3 check-ins and BP, sugar, oxygen and fever readings checked by rules. Alerts to family and village doctor; weekly family summary.'),
('Doctor asks first','On AMBER the MBBS doctor can ask the village doctor a question by SMS, or write their own plan. The AI rewrites it in Banglish; a checker refuses any changed drug or number.'),
('Village doctor learning','When a doctor corrects a plan, the village doctor gets a one-line lesson SMS with its guideline. Admin tracks, per topic, whether the same mistake stops.'),
('Outbreak signals','Flags a union when a symptom rises well above its recent weeks and its share of cases. Backtest on Bangladesh dengue data 2013-2026: 6 of 7 epidemic years flagged, 1.7 months before the peak, no false alarms.'),
('Unknown cases go to a doctor','A complaint outside the rules is never answered GREEN; it goes AMBER. The AI may raise a concern but can never lower a verdict.'),
('Referral and follow-up','RED gives a referral code the hospital can open. Doctors can order BP or HbA1c follow-ups, and rising readings raise an alert.'),
('A page for every role','Village doctor, patient and family pages mirror the SMS. MBBS doctor queue with live notifications. Admin shows doctor payouts owed.'),
('Bangla and any phone','Banglish by default, Bangla-script SMS on request, Bengali digits accepted. Bangla and English website. No app to install.')]
for i,(t,d) in enumerate(items):
 x=44+(i%2)*262;y=384+(i//2)*96
 txt(x,y,t,12.5,'B',ac,245);para(x,y+17,d,245,10)
txt(44,772,'Prototype rules require clinical validation before patient use.',11,'B',ac)
start('05   /   Technical implementation')
head('Who makes','the decision?')
para(44,194,'The AI reads messy Banglish or Bangla and writes the reply text. Versioned rules decide every verdict and dose. An MBBS doctor approves every AMBER case.',505,14)
for i,(a,b) in enumerate([('01   READ','AI extracts age, weight, symptoms, vitals and planned drugs as validated JSON'),('02   MAP','Brand names fuzzy-matched to generics in our drug list (Napa, Ace = paracetamol)'),('03   DECIDE','Rule engine: danger signs, dose per kg, duplicates, interactions, antibiotics'),('04   CHECK','Output checker blocks any drug or number the rules did not allow'),('05   REVIEW','AMBER goes to the doctor dashboard; the decision returns to the same case')]):
 y=262+i*40;box(44,y,507,38,ink);txt(57,y+24,a,11,'M',lime);txt(150,y+24,b,10.5,'A',paper,395)
block(486,'AI model and fallback','The live service uses an OpenAI model through one provider-agnostic client; Gemini is supported as a backup. With no key or on failure, a rule-based reader and template replies take over, so the service never stops. The AI also summarises cases for doctors, reads free-text check-ins and writes the weekly family summary.')
block(626,'Knowledge and checks','Replies cite the WHO IMCI chart booklet. A 162-message case library gives the AI examples and an offline gate that must catch every RED (68 of 68). 310 automated tests and 39 clinical cases. FastAPI, Supabase PostgreSQL with encrypted fields, Next.js.')
link(44,762,'Architecture and safeguards',repo+'/blob/main/docs/ARCHITECTURE.md')
start('06   /   Applink integration',True)
head('What crossed','the live network?')
para(44,194,'AshwasSMS   /   keyword ashwassms on 21213   /   Banglalink limited production',505,13,lime,'M')
block(245,'Subscription   /   Live','Users join by SMS (START ashwassms, reply A) or by Applink OTP on the website. Tested SIMs show REGISTERED. Charge: BDT 1 a day (BDT 1.39 with tax).')
block(355,'SMS both ways   /   Live','Village doctors text cases to 21213 and get verdicts back from ASHWAS. Patients and families reply to check-ins. Every message is logged.')
block(452,'OTP   /   Live','Web sign-in and patient consent use Applink OTP. If Applink refuses a new code, the earlier one stays valid; if OTP fails, our own consent code is sent.')
block(562,'Full flow   /   18 Dec, 22:14 to 22:31','Case, GREEN dose, KA enrolment, patient consent, DISP OK, prescription, chest-pain check-in, RED referral to the village doctor and a family alert.')
block(672,'CaaS and USSD   /   Simulated','The BDT 10 doctor review charge and USSD menus work in the simulator. USSD is not in the current carrier setup.')
start('07   /   Business & marketing')
head('A six-month pilot','with village providers.')
para(44,190,'Every number that receives Ashwas SMS (village doctor, patient, family) subscribes for BDT 1 a day, about BDT 30 a month, and can leave with STOP. A doctor-reviewed case adds BDT 10 with consent, of which BDT 7 goes to the reviewing doctor.',505,13)
box(44,272,507,113,ink)
txt(59,298,'MONTH 6 TARGET   /   ILLUSTRATIVE MONTHLY BILLING',11,'M',lime)
txt(59,333,'300 numbers + 200 reviews = BDT 11,000',21,'B',paper)
para(59,358,'100 doctors, 100 patients, 100 family at BDT 30 = BDT 9,000, plus BDT 2,000 in reviews. BDT 9,600 left after doctor fees, before operator share and costs.',479,11,paper)
for i,(a,b) in enumerate([('01','Recruit two reviewing doctors. Validate the rules and agree on escalation hours before any patient pilot.'),('02','Demonstrate fictional cases at ten pharmacies. Test whether providers understand pricing and consent.'),('03','Invite 20 providers after safety clearance. Measure delivery failures and time to review.'),('04','Run Bangla counter demonstrations with pharmacy partners. Aim for 40 paying providers.'),('05','Use referrals and short training sessions to reach 70 providers. Track renewal and support costs.'),('06','Target 100 providers, 100 enrolled patients and 200 reviews. Expand only if review times and unit costs are sustainable.')]):
 y=412+42*i;txt(44,y,'M'+a,13,'M',ac);para(108,y,b,440,11)
txt(44,672,'Marketing plan',16,'B',ac)
y=694
for t in ['Village doctors: live demos at pharmacy counters and village doctor association meetings; the first doctor review free; a free review for each doctor referred.','Families: the village doctor offers Kemon Achen at the visit; the first SMS explains the BDT 1 a day charge and STOP.','Partners: ask Banglalink and Applink to promote it to rural subscribers; NGOs and child-health programmes sponsor districts.']:
 y=para(44,y,t,505,10.5)+2
start('08   /   Blank Page Challenge',True)
head('One real case,','three phones, 17 minutes.')
para(44,190,'Captured on 18 December 2026 on whitelisted Banglalink SIMs. The patient is fictional; the messages are real carrier SMS.',505,13)
C='docs/proposal/assets/'
for i,(a,label) in enumerate([('02-green.png','01   GREEN DOSE'),('04-otp.png','02   CONSENT ASKED'),('07-red.png','03   RED ALERT')]):
 x=44+i*173;fit(C+a,x,238,161,250);txt(x,506,label,10,'M',lime)
txt(44,546,'Not yet, and next',18,'B')
y=572
for t in ['Not yet: a doctor must sign off the clinical rules and lesson texts, and the drug list must be checked against DGDA. Reminders: 12 are scheduled on the live server for this patient, the first at 08:00 on 19 December.','We do not diagnose patients, detect fake medicines or replace doctors. Patients never chat with the AI.','Next: Bangla-script SMS once Applink confirms Unicode, USSD when provisioned, district signals for NGOs, voice for low-literacy users.']:
 y=para(44,y,t,505,11.5,paper)+6
link(44,762,'Try a fictional case',demo);link(315,762,'Explore the source code',repo)
doc.set_metadata({'title':'Ashwas | FOUR04 | AppQuest 2.0','author':'Team FOUR04, AUST'})
doc.subset_fonts()
doc.save(out,garbage=4,deflate=True)
d=f.open(out);o=Image.new('RGB',(4*239,2*338))
for i,p in enumerate(d):
 pix=p.get_pixmap(matrix=f.Matrix(.4,.4));o.paste(Image.frombytes('RGB',(pix.width,pix.height),pix.samples),(239*(i%4),338*(i//4)))
o.save(tmp/'proposal-check.jpg',quality=93)
print(len(d),out.stat().st_size)

