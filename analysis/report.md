# Analiza povijesti razgovora — Bankarski chatbot (Zadatak 3)

## 1. Kako sam pristupila podacima
Iz aplikacije (ekran *History*) preuzela sam Excel datoteku (`chatbot-conversations-20261215-154157.xlsx`) koja ima dvije kartice: `Conversations` (popis razgovora) i `Messages` (sve pojedinačne poruke).

U datoteci je ukupno bilo 108 razgovora (346 poruka). Prvih **100 razgovora** (320 poruka, iz travnja i svibnja 2026.) su izvorni sintetički razgovori iz baze, dok je preostalih **8 razgovora** (26 poruka, od 14. 12. 2026.) nastalo tijekom mog testiranja prethodnih zadataka. Da rezultati budu točni, analizirala sam samo tih izvornih 100 razgovora.

**Važna napomena i ograničenja:**
- U bazi nemamo ručno upisanu „stvarnu” namjeru korisnika za svaku poruku, pa to što je chatbot odabrao neku rutu ne znači automatski da je pogodio što je korisnik htio.
- Korisnici nisu ocijenili svaki odgovor (25 od 110 stvarnih odgovora nema ocjenu, a uvodne `welcome` poruke se uopće ne ocjenjuju), pa ocjene pokazuju dobar dio slike, ali ne i potpunu istinu.

---

## 2. Osnovne brojke (činjenice iz podataka)
U 100 analiziranih razgovora:
- **Tko razgovara s botom:** **75 razgovora** vodili su prijavljeni (poznati) korisnici, a **25 razgovora** anonimni korisnici.
- **Koliko traju razgovori:** **90 razgovora** ima samo 3 poruke (pozdrav bota, jedno pitanje korisnika i jedan odgovor bota). Samo **10 razgovora** ima 5 poruka (dva pitanja korisnika i dva odgovora bota) — i svi su kod prijavljenih korisnika.
- **Poruke i ocjene:** Od ukupno 320 poruka, **110** su pitanja korisnika, a **210** poruke asistenta (100 uvodnih `welcome` poruka + **110 stvarnih odgovora**).
  - Od 110 stvarnih odgovora: **50** je ocijenjeno pozitivno (`positive`), **35** negativno (`negative`), a **25** nije ocijenjeno.
  - Ako gledamo samo ocijenjene odgovore (njih 85), **58,8%** je pozitivno, a **41,2%** negativno.
- **Prijenos na agenta (`handoff`):** **92** razgovora ostala su aktivna (`active`), a **8** razgovora prebačeno je ljudskom agentu (`handoff_requested`).

---

## 3. Kako su se raspodijelile rute, fallback i prijenos na agenta
Pogledajmo kako se ponašalo **110 stvarnih odgovora** chatbota po temama (rutama):

| Tema / Ruta (`route_id`) | Broj odgovora | Udio (%) | Pozitivno | Negativno | Bez ocjene | Udio negativnih među ocijenjenima |
|---|---:|---:|---:|---:|---:|---:|
| `loan_info` (krediti) | 26 | 23,6% | 11 | 3 | 12 | 21,4% |
| `small_talk` (opći razgovor) | 17 | 15,5% | 5 | 7 | 5 | 58,3% |
| `fallback` (bot ne razumije) | 14 | 12,7% | 0 | 13 | 1 | 100,0% |
| `card_blocking` (blokada kartice) | 13 | 11,8% | 9 | 4 | 0 | 30,8% |
| `account_balance` (stanje računa) | 12 | 10,9% | 0 | 5 | 7 | 100,0% |
| `redis_counter` (brojač) | 10 | 9,1% | 9 | 1 | 0 | 10,0% |
| `weather_lookup` (vrijeme) | 10 | 9,1% | 8 | 2 | 0 | 20,0% |
| `agent_handoff` (ljudski agent) | 8 | 7,3% | 8 | 0 | 0 | 0,0% |

![Raspodjela ruta i korisničkih ocjena](routes_and_ratings.png)

- **Što radi dobro:** Pitanja o kreditima (`loan_info`) su najčešća i većinom dobivaju pozitivne ocjene. Također, kad korisnik uđe u `agent_handoff` ili koristi akcije (`redis_counter`, `weather_lookup`), ocjene su uglavnom pozitivne.
- **Gdje nastaje `fallback` (14 puta):** Svaki ocijenjeni `fallback` odgovor dobio je negativnu ocjenu (13 od 13). U `fallback` odlaze pitanja za koja bot u početku nije imao pripremljene odgovore (npr. instant SEPA plaćanja, promjena trajnog naloga, dnevni limit na bankomatu, štednja za dijete, naknade za inozemna plaćanja).
- **Prijenos na agenta (`agent_handoff`):** Kad bot prepozna da korisnik želi agenta, prebacivanje radi odlično (8 od 8 pozitivnih ocjena). Problem je što dio korisnika koji traži živu osobu uopće ne uđe u tu rutu, nego završi u `fallbacku`.

---

## 4. Razlika između prijavljenih i anonimnih korisnika
![Usporedba poznatih i anonimnih korisnika](user_segment_comparison.png)

- **Prijavljeni korisnici (75 razgovora):** češće postavljaju konkretna bankarska pitanja na koja bot nema odgovor, pa imaju više `fallbacka` (**14,1%**), ali rijetko traže agenta (**3,5%**). Od ocijenjenih odgovora pozitivno je **58,5%**.
- **Anonimni korisnici (25 razgovora):** svi njihovi razgovori završe u 3 poruke. Imaju manje `fallbacka` (**8,0%**), ali puno češće odlaze na ljudskog agenta (**20,0%**). Od ocijenjenih odgovora pozitivno je **60,0%**.

---

## 5. Konkretni primjeri problema iz razgovora
Pregledom pojedinačnih poruka izdvojila sam pet glavnih situacija koje muče korisnike:
1. **Korisnik traži agenta, a bot ga ne razumije:** Rečenica *"I want a real person, please."* dvaput je završila u `fallbacku` (uz negativnu ocjenu) umjesto da spoji korisnika s agentom.
2. **Odgovori bez pronađenih dokumenata (`retrieved_documents`):** Kod tema `loan_info` i `card_blocking` (ukupno 39 odgovora), u **6 slučajeva** bot nije povukao nijedan dokument (`[]`), i svih 6 je dobilo negativnu ocjenu. Osim toga, kod blokade kartice bot je jednom dao opasan savjet (*"Pričekajte do sutra i provjerite hoće li se kartica pojaviti..."*), što je korisnik negativno ocijenio.
3. **Nezadovoljstvo oko stanja računa (`account_balance`):** Nijedan korisnik nije pozitivno ocijenio ovu rutu (0 pozitivnih, 5 negativnih) jer korisnici očekuju vidjeti svoje stanje računa, a bot im samo kaže da nema pristup tim podacima.
4. **Pad vanjskog servisa za vrijeme (`weather_lookup`):** U 2 od 10 pokušaja akcija nije uspjela dohvatiti prognozu (`"ok": false`), pa su korisnici dali negativnu ocjenu.
5. **Gubitak niti u duljim razgovorima:** U razgovorima od 5 poruka korisnik prvo pita za kredit (`loan_info`), a kad u sljedećoj poruci pita *"What documents do I need?"*, bot ponekad zaboravi o čemu se pričalo i prebaci razgovor u `small_talk` uz općenit odgovor i negativnu ocjenu.

---

## 6. Zaključci (moja interpretacija)
- **Prednosti chatbota:** Brz je i pouzdan kada je tema jasno pokrivena dokumentima (krediti, blokada kartice kad pronađe dokument) i kad pokreće jasne akcije (brojač, prijenos na agenta).
- **Glavne slabosti:** Nedostaju mu informacije o čestim bankarskim uslugama (limiti, štednja, plaćanja), ne prepoznaje sve načine na koje ljudi traže ljudskog agenta, ponekad izmišlja odgovor kad ne pronađe dokument i gubi kontekst kod potpitanja.
- **Ograničenje same analize:** Podaci su sintetički i razgovori su vrlo kratki (uglavnom jedno pitanje i jedan odgovor), pa u stvarnom radu s pravim klijentima mogu iskočiti i dodatni problemi kojih ovdje nema.

---

## 7. Što bih preporučila da se prvo popravi (po prioritetu)
1. **Prioritet 1 — Bolje prepoznavanje agenta i dodavanje nedostajućih tema:** Dodati više primjera za prebacivanje na agenta (npr. *"real person"*) i proširiti bazu znanja temama koje stalno padaju u `fallback` (štednja, limiti na bankomatu, plaćanja i naknade — dio toga je već dodan u Zadatku 1).
2. **Prioritet 2 — Stroža provjera dokumenata kod RAG ruta:** Zabraniti botu da pogađa odgovor kad nije pronašao nijedan dokument (`[]`) te pooštriti upute za osjetljive teme poput blokade kartice.
3. **Prioritet 3 — Praćenje konteksta u višekoračnim razgovorima:** Povezati kratka potpitanja (npr. *"Koji dokumenti mi trebaju?"*) s temom prethodnog pitanja da ne završe u `small_talku`.
4. **Prioritet 4 — Korisniji odgovori kad nešto ne radi ili nije podržano:** Kod upita za stanje računa korisniku odmah ponuditi opciju spajanja s agentom ili uputu za mobilno bankarstvo, a kod tehničke greške (npr. prognoza) dati jasniju poruku s prijedlogom ponovnog pokušaja.