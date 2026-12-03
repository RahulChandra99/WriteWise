"""System-wide autocorrect. Runs locally (no AI, no internet): fixes common typos when
you press space, comma or full stop — or, in coach mode, only tells you about them."""
import threading
import time

from . import platform_io

COMMON_TYPOS = """
teh:the adn:and taht:that thier:their recieve:receive recieved:received beleive:believe
definately:definitely definatly:definitely seperate:separate occured:occurred occurence:occurrence
untill:until wich:which whith:with becuase:because becasue:because beacuse:because thats:that's
dont:don't doesnt:doesn't didnt:didn't cant:can't wont:won't isnt:isn't wasnt:wasn't arent:aren't
couldnt:couldn't shouldnt:shouldn't wouldnt:wouldn't im:I'm ive:I've youre:you're theyre:they're
alot:a_lot accomodate:accommodate acheive:achieve adress:address agressive:aggressive apparantly:apparently
arguement:argument basicly:basically begining:beginning calender:calendar collegue:colleague
comming:coming commited:committed completly:completely concious:conscious enviroment:environment
excercise:exercise existance:existence experiance:experience familar:familiar finaly:finally
foriegn:foreign freind:friend frist:first goverment:government grammer:grammar happend:happened
harrass:harass hieght:height immediatly:immediately independant:independent interupt:interrupt
knowlege:knowledge liason:liaison libary:library lisence:license maintainance:maintenance
millenium:millennium mispell:misspell neccessary:necessary necesary:necessary noticable:noticeable
ocassion:occasion occassion:occasion persue:pursue posession:possession prefered:preferred
probaly:probably publically:publicly realy:really reccomend:recommend recomend:recommend
refered:referred relevent:relevant religous:religious remeber:remember resturant:restaurant
rythm:rhythm schedual:schedule sence:sense similiar:similar sincerly:sincerely speach:speech
succesful:successful sucessful:successful suprise:surprise tommorow:tomorrow tomorow:tomorrow
tounge:tongue truely:truly twelth:twelfth tyrany:tyranny wierd:weird whcih:which wehn:when
waht:what woudl:would coudl:could shoudl:should hte:the jsut:just knwo:know konw:know
mroe:more nto:not yuo:you yoru:your tihs:this thsi:this htis:this ahve:have hvae:have
appologize:apologize appreciat:appreciate oppurtunity:opportunity opportunaty:opportunity
responsability:responsibility resposibility:responsibility buisness:business bussiness:business
carefull:careful cheif:chief concensus:consensus dissapoint:disappoint dissapointed:disappointed
embarass:embarrass embarassed:embarrassed equiptment:equipment explaination:explanation fourty:forty
gaurd:guard guage:gauge hapen:happen hapened:happened helpfull:helpful hopefuly:hopefully
intresting:interesting interessting:interesting langauge:language languege:language lenght:length
managment:management meeing:meeting meetign:meeting mesage:message messege:message minuite:minute
noone:no_one occurr:occur paralel:parallel peice:piece percieve:perceive posible:possible
potatos:potatoes prefrence:preference privelege:privilege questionaire:questionnaire reciept:receipt
rember:remember repitition:repetition seige:siege stragety:strategy strenght:strength studing:studying
thankyou:thank_you threshhold:threshold togather:together tommorrow:tomorrow unfortunatly:unfortunately
usefull:useful vaccuum:vacuum vehical:vehicle wether:whether wheather:weather whereever:wherever
writting:writing writen:written yesterdy:yesterday
"""

BUILTIN = {k: v.replace("_", " ") for k, v in (p.split(":", 1) for p in COMMON_TYPOS.split()) if k != v}
DELIMS = {" ", ",", "."}


def _match_case(src: str, fix: str) -> str:
    if src.isupper() and len(src) > 1:
        return fix.upper()
    if src[:1].isupper():
        return fix[:1].upper() + fix[1:]
    return fix


class AutoCorrect:
    def __init__(self, get_mode, get_personal, on_correct):
        """get_mode() -> 'off'|'fix'|'fix_notify'|'coach'; get_personal() -> dict;
        on_correct(wrong, right, mode) is called after each correction / coaching note."""
        self.get_mode = get_mode
        self.get_personal = get_personal
        self.on_correct = on_correct
        self.buf = []
        self.injecting = False

    def reset(self):
        self.buf = []

    def feed_char(self, ch: str):
        if self.injecting or self.get_mode() == "off":
            return
        if ch in DELIMS:
            word = "".join(self.buf)
            self.buf = []
            if len(word) >= 2:
                self._check(word, ch)
        elif ch.isalpha() or ch == "'":
            self.buf.append(ch)
            del self.buf[:-40]
        else:
            self.buf = []

    def backspace(self):
        if not self.injecting and self.buf:
            self.buf.pop()

    def _check(self, word, delim):
        key = word.lower()
        fix = self.get_personal().get(key) or BUILTIN.get(key)
        if not fix or fix == key:
            return
        fix = _match_case(word, fix)
        mode = self.get_mode()
        if mode == "coach":
            self.on_correct(word, fix, mode)
            return
        threading.Thread(target=self._replace, args=(word, fix, delim, mode), daemon=True).start()

    def _replace(self, word, fix, delim, mode):
        time.sleep(0.04)  # let the delimiter reach the app first
        self.injecting = True
        try:
            platform_io.type_text(len(word) + 1, fix + delim)
        finally:
            time.sleep(0.06)
            self.injecting = False
        self.on_correct(word, fix, mode)
