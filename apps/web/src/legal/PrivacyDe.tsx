import type { Impressum } from "./impressum";
import { Provider } from "./Provider";

/** Datenschutzerklärung (verbindliche Fassung). Entwurf, keine Rechtsberatung (docs/legal/README.md). */
export function PrivacyDe({ impressum }: { impressum: Impressum }) {
  return (
    <>
      <h2>1. Wer ist verantwortlich?</h2>
      <p>Verantwortlich für die Verarbeitung Ihrer Daten auf dieser Website und in Belegfluss ist:</p>
      <Provider impressum={impressum} emailLabel="E-Mail" missing="(noch nicht eingetragen)" />
      <p>
        Belegfluss ist ein kostenloser Pilot einer Privatperson. Ein Datenschutzbeauftragter ist nicht
        benannt.
      </p>

      <h2>2. Kurz gesagt</h2>
      <ul>
        <li>Ihre Belege werden in Rechenzentren in der EU gespeichert und verarbeitet.</li>
        <li>Kein Tracking, keine Werbung, keine Cookies zu Analysezwecken.</li>
        <li>
          Wir verkaufen keine Daten. Weitergegeben werden sie nur an die Dienstleister in Abschnitt 9,
          die in unserem Auftrag arbeiten.
        </li>
        <li>
          Sie können jederzeit alle Ihre Daten herunterladen und Ihr Konto löschen: Einstellungen → Ihre
          Daten.
        </li>
      </ul>

      <h2>3. Besuch der Website</h2>
      <p>
        Beim Aufruf überträgt Ihr Browser technisch notwendige Daten: IP-Adresse, Zeitpunkt, die
        aufgerufene Adresse und die Browserkennung. Wir verarbeiten sie, um die Seiten auszuliefern und
        den Betrieb abzusichern (Art. 6 Abs. 1 lit. f DSGVO; berechtigtes Interesse: ein sicherer,
        stabiler Dienst).
      </p>
      <p>
        Unsere Betriebsdaten (Telemetrie) halten fest, welche Anfragen die App an unseren Server stellt,
        mit Ergebnis und Dauer, sowie zufällige Kennungen von Organisation und Beleg. Sie enthalten keine
        Inhalte Ihrer Belege und keine Dateinamen; IP-Adressen werden beim Speichern unkenntlich gemacht.
        Speicherdauer: 30 Tage.
      </p>
      <h3>Speicher im Browser</h3>
      <ul>
        <li>
          <strong>Sprachwahl:</strong> ein Cookie „locale“ mit der Sprache, die Sie selbst gewählt
          haben, für ein Jahr.
        </li>
        <li>
          <strong>Anmeldung:</strong> Ihre Anmeldesitzung liegt im Sitzungsspeicher des Browsers und ist
          beim Schließen des Tabs gelöscht. Die Anmeldeseite von Microsoft setzt eigene Cookies für die
          Anmeldung.
        </li>
      </ul>
      <p>
        Beides ist für den Dienst, den Sie ausdrücklich nutzen wollen, unbedingt erforderlich (§ 25 Abs. 2
        Nr. 2 TDDDG). Deshalb fragen wir dafür keine Einwilligung ab.
      </p>

      <h2>4. Anmeldung und Konto</h2>
      <p>
        Für die Anmeldung nutzen wir Microsoft Entra External ID. Dort werden Ihre E-Mail-Adresse und Ihr
        Anzeigename gespeichert. Sie melden sich mit einem Einmalcode per E-Mail an, ohne Passwort.
        Microsoft bewahrt die Anmeldeprotokolle 7 Tage auf.
      </p>
      <p>In Belegfluss selbst speichern wir zu Ihrem Konto nur:</p>
      <ul>
        <li>zufällige Kennungen und die Kennung aus der Anmeldung, nicht aber Ihre E-Mail-Adresse</li>
        <li>das Datum der Registrierung</li>
        <li>Ihre Zustimmung zu den Nutzungsbedingungen (Fassung und Zeitpunkt)</li>
        <li>Ihre Einwilligung nach Abschnitt 7, falls Sie sie erteilen</li>
        <li>
          ein Protokoll Ihrer Aktionen: Aktion, Zeitpunkt und Kennungen, keine Inhalte. Die Mitglieder Ihrer
          Organisation sehen es unter Einstellungen → Aktivität.
        </li>
      </ul>
      <p>
        Rechtsgrundlage ist der Nutzungsvertrag (Art. 6 Abs. 1 lit. b DSGVO). Das Protokoll dient der
        Nachvollziehbarkeit und Sicherheit (Art. 6 Abs. 1 lit. f DSGVO) und dem Nachweis von
        Einwilligungen (Art. 6 Abs. 1 lit. c i. V. m. Art. 7 Abs. 1 DSGVO). Speicherdauer: bis Sie Ihr
        Konto löschen.
      </p>

      <h2>5. Ihre Belege</h2>
      <p>
        Was Sie hochladen (E-Rechnungen als XML, PDFs, Fotos), enthält oft personenbezogene Daten: Ihre
        eigenen und die Ihrer Geschäftspartner, etwa Namen, Anschriften, Umsatzsteuer-Identifikationsnummern,
        Bankverbindungen und Beträge. Mit einem Beleg geschieht Folgendes:
      </p>
      <ul>
        <li>Wir speichern das Original unverändert und verschlüsselt.</li>
        <li>
          Wir lesen die Daten aus: E-Rechnungen direkt aus dem XML, andere PDFs und Fotos mit einem
          KI-Modell (Abschnitt 6).
        </li>
        <li>
          Wir prüfen sie mit dem offiziellen Prüfwerkzeug für XRechnung (KoSIT-Validator, läuft in unserer
          eigenen Umgebung) und mit eigenen Regeln.
        </li>
        <li>Sie sehen, korrigieren, geben frei und exportieren.</li>
      </ul>
      <p>
        Für die Daten Ihrer Geschäftspartner in den Belegen arbeiten wir als Ihr Auftragsverarbeiter
        (Art. 28 DSGVO). Der Vertrag dazu ist Teil der Nutzungsbedingungen. Für Ihre eigenen Daten ist
        die Rechtsgrundlage der Nutzungsvertrag (Art. 6 Abs. 1 lit. b DSGVO).
      </p>
      <p>
        Speicherdauer: bis Sie den Beleg oder Ihr Konto löschen. Einzelne Belege löschen Sie selbst auf
        der Seite des Belegs. Unter Einstellungen können Sie außerdem festlegen, dass Belege 3, 6, 12 oder
        24 Monate nach dem Hochladen automatisch gelöscht werden; ab Werk ist das aus.
      </p>
      <p>
        Es gibt keine automatisierte Entscheidung im Sinne von Art. 22 DSGVO: Die KI schlägt Werte vor,
        Sie prüfen und geben frei.
      </p>
      <h3>Belege per E-Mail</h3>
      <p>
        Nur wenn Sie in den Einstellungen das E-Mail-Postfach einschalten, erhalten Sie eine eigene
        Belegfluss-Adresse. E-Mails an diese Adresse nimmt Mailgun für uns entgegen (Abschnitt 9) und leitet
        sie an Belegfluss weiter:
      </p>
      <ul>
        <li>Wir übernehmen nur die Anhänge als Belege (PDF, XML, Bilder), wie bei einem Upload.</li>
        <li>
          Absender, Betreff und Text der E-Mail speichern wir nicht. Wir speichern je E-Mail nur den Zeitpunkt,
          wie viele Anhänge übernommen wurden, und einen Prüfwert der Nachrichtenkennung, damit dieselbe
          E-Mail keine doppelten Belege erzeugt.
        </li>
        <li>Ihre Adresse speichern wir nur als Prüfwert. Sie können sie jederzeit ersetzen oder abschalten.</li>
      </ul>

      <h3>E-Mails von Belegfluss</h3>
      <p>Nur wenn Sie in den Einstellungen eine Adresse eintragen:</p>
      <ul>
        <li>
          Hinweise für Sie: höchstens einmal am Tag, wenn neue Belege Ihre Prüfung brauchen. Sie enthalten
          Anzahlen und einen Link, keine Rechnungsdaten.
        </li>
        <li>
          Ihr Steuerberater: einmal im Monat ein Link zu den freigegebenen Belegen des Vormonats. Wer den
          Link hat, kann sie 14 Tage lang ohne Konto herunterladen. Wenn Sie den Steuerberater ausschalten,
          endet der Link sofort.
        </li>
        <li>
          Jede Adresse erhält zuerst einen Bestätigungslink (Double-Opt-in). Bis zur Bestätigung senden wir
          ihr nichts weiter. Jeder Hinweis und jeder Monatslink enthält einen Link zum Abbestellen.
        </li>
        <li>
          Wir speichern die Adresse, ihre Sprache und den Zeitpunkt der Bestätigung. Für Ihre eigenen
          Hinweise ist die Rechtsgrundlage der Vertrag (Art. 6 Abs. 1 lit. b DSGVO). Die Adresse Ihres
          Steuerberaters sind Daten eines Dritten: Wir nutzen sie in Ihrem Auftrag, um die Belege
          weiterzugeben, die Sie teilen möchten (Art. 6 Abs. 1 lit. f DSGVO, Ihr berechtigtes Interesse an
          Ihrer Buchhaltung).
        </li>
        <li>
          Wir senden diese E-Mails mit Azure Communication Services von Microsoft (Abschnitt 9), das sie in
          der EU verarbeitet.
        </li>
      </ul>

      <h2>6. Auslesen mit KI (Azure OpenAI)</h2>
      <p>
        PDFs und Fotos ohne eingebettete E-Rechnung lesen wir mit einem KI-Modell in Microsoft Azure
        OpenAI aus. Dafür senden wir Text und Bilder von höchstens drei Seiten.
      </p>
      <ul>
        <li>Die Verarbeitung findet in der EU statt („Data Zone EU“).</li>
        <li>
          Nach Angaben von Microsoft werden Eingaben und Ausgaben nicht zum Training von Modellen
          verwendet.
        </li>
        <li>
          Microsoft kann Eingaben und Ausgaben zur Erkennung von Missbrauch speichern, in der EU. Prüfen
          Menschen sie, dann nur Personen im Europäischen Wirtschaftsraum.
        </li>
      </ul>

      <h2>7. Freiwillig: Nutzung zur Verbesserung</h2>
      <p>
        <strong>Nur wenn Sie zustimmen,</strong> nutzen wir Ihre Belege, die daraus gelesenen Daten und
        Ihre Korrekturen, um zu messen, wie genau Belegfluss liest, und um das Auslesen zu verbessern:
        als Testfälle, für bessere Anweisungen an das Modell und zum Training eines eigenen Lesemodells.
      </p>
      <ul>
        <li>Die Daten bleiben in der EU und werden nicht veröffentlicht.</li>
        <li>Nur der Anbieter nutzt sie.</li>
        <li>
          Veröffentlicht werden höchstens zusammengefasste Kennzahlen ohne Inhalte, etwa „92 % der
          Rechnungsnummern richtig gelesen“.
        </li>
      </ul>
      <p>
        Rechtsgrundlage für Ihre eigenen Daten ist Ihre Einwilligung (Art. 6 Abs. 1 lit. a DSGVO). Für
        Daten Dritter in diesen Belegen ist es unser berechtigtes Interesse an einer genauen und
        zuverlässigen Belegerkennung (Art. 6 Abs. 1 lit. f DSGVO), beschränkt auf Konten mit
        Einwilligung.
      </p>
      <p>
        <strong>Widerruf:</strong> jederzeit in den Einstellungen, mit Wirkung für die Zukunft.
      </p>
      <ul>
        <li>Danach nutzen wir Ihre Daten nicht mehr dafür.</li>
        <li>Wir entfernen sie aus Testsätzen und Trainingsdaten.</li>
        <li>Ein Modell, das schon damit trainiert wurde, ersetzen wir beim nächsten Training.</li>
      </ul>
      <p>Ohne diese Einwilligung entsteht Ihnen kein Nachteil.</p>

      <h2>8. E-Mails an uns</h2>
      <p>
        Wenn Sie uns schreiben, zum Beispiel über den Feedback-Link, verarbeiten wir Ihre E-Mail-Adresse
        und Ihre Nachricht, um zu antworten (Art. 6 Abs. 1 lit. b oder f DSGVO). Speicherdauer: bis die
        Anfrage erledigt ist, höchstens 12 Monate. Die E-Mails verarbeitet unser E-Mail-Anbieter.
      </p>

      <h2>9. Empfänger und Dienstleister</h2>
      <ul>
        <li>
          <strong>Microsoft</strong> als Auftragsverarbeiter, auf Grundlage des Datenschutznachtrags von
          Microsoft (Products and Services Data Protection Addendum):
          <ul>
            <li>
              Microsoft Azure: Hosting, Datenbank, Dateispeicher, Azure OpenAI und Azure Communication Services
              für E-Mails von Belegfluss
            </li>
            <li>Microsoft Entra External ID: Anmeldung</li>
          </ul>
          Standorte: Irland (Region Nordeuropa) und Deutschland. Die KI-Verarbeitung findet in der EU
          statt.
        </li>
        <li>
          <strong>Mailgun</strong> (eine Marke des Sinch-Konzerns) als Auftragsverarbeiter, nur wenn Sie das
          E-Mail-Postfach einschalten: Empfang der E-Mails an Ihre Belegfluss-Adresse. Region EU,
          Rechenzentrum in Belgien. Wir nutzen nur die Weiterleitung, nicht die Speicherfunktion von Mailgun.
          Mailgun bewahrt Zustellprotokolle 1 Tag auf.
        </li>
        <li>
          <strong>Unser E-Mail-Anbieter,</strong> für E-Mails an uns.
        </li>
      </ul>
      <p>
        Microsoft gehört zu einem Konzern mit Sitz in den USA. Einen Zugriff aus Ländern außerhalb der EU,
        etwa im Rahmen von Support, können wir nicht völlig ausschließen. Microsoft sichert solche
        Übermittlungen nach seinem Datenschutznachtrag durch geeignete Garantien ab (Art. 46 DSGVO).
      </p>
      <p>
        Zu Mailgun gehört eine Gesellschaft in den USA (Mailgun Technologies, Inc.). Sie ist nach eigener
        Angabe nach dem EU-U.S. Data Privacy Framework zertifiziert (Art. 45 DSGVO); der Datenschutzvertrag
        von Sinch sieht zusätzlich die Standardvertragsklauseln der EU-Kommission vor (Art. 46 DSGVO).
      </p>

      <h2>10. Speicherdauer im Überblick</h2>
      <ul>
        <li>
          Konto und Belege: bis Sie Ihr Konto löschen; einzelne Belege, bis Sie sie löschen oder die von
          Ihnen gewählte Aufbewahrungsdauer abläuft (3, 6, 12 oder 24 Monate nach dem Hochladen; ab Werk aus).
        </li>
        <li>
          Nach der Löschung bleiben Ihre Daten noch höchstens 7 Tage in Datenbanksicherungen und im
          Wiederherstellungsspeicher für gelöschte Dateien.
        </li>
        <li>
          Ihr Anmeldekonto bei Microsoft (E-Mail-Adresse, Anzeigename) löschen wir spätestens 30 Tage nach
          Ihrer Kontolöschung.
        </li>
        <li>Betriebsdaten ohne Inhalte: 30 Tage. Anmeldeprotokolle bei Microsoft: 7 Tage.</li>
        <li>E-Mails an uns: bis die Anfrage erledigt ist, höchstens 12 Monate.</li>
        <li>
          E-Mail-Postfach: Zeitpunkt und Zahl der Anhänge je E-Mail 90 Tage; Prüfwerte gegen das
          Wiedereinspielen von Zustellungen 2 Tage; Zustellprotokolle bei Mailgun 1 Tag.
        </li>
        <li>
          Adressen für E-Mails von Belegfluss: bis Sie sie ausschalten, den Abbestell-Link nutzen oder Ihr
          Konto löschen; nie bestätigte Adressen 30 Tage. Links an Ihren Steuerberater: 14 Tage gültig.
        </li>
        <li>Es bleibt nur ein Löschvermerk mit einer zufälligen Kennung.</li>
      </ul>

      <h2>11. Ihre Rechte</h2>
      <p>Sie haben das Recht auf:</p>
      <ul>
        <li>Auskunft (Art. 15 DSGVO)</li>
        <li>Berichtigung (Art. 16)</li>
        <li>Löschung (Art. 17)</li>
        <li>Einschränkung der Verarbeitung (Art. 18)</li>
        <li>Datenübertragbarkeit (Art. 20)</li>
        <li>Widerspruch gegen Verarbeitungen auf Grundlage berechtigter Interessen (Art. 21)</li>
        <li>Widerruf erteilter Einwilligungen mit Wirkung für die Zukunft (Art. 7 Abs. 3)</li>
      </ul>
      <p>
        <strong>Selbst erledigen:</strong> In der App unter Einstellungen → Ihre Daten können Sie alle
        Daten herunterladen, Ihre Einwilligung ändern und Ihr Konto löschen. Einzelne Belege löschen Sie
        auf der Seite des Belegs. Alles andere per E-Mail (Abschnitt 1).
      </p>
      <p>
        Sie können sich bei einer Datenschutz-Aufsichtsbehörde beschweren (Art. 77 DSGVO), insbesondere
        in dem EU-Staat, in dem Sie wohnen oder arbeiten.
      </p>

      <h2>12. Müssen Sie Daten angeben?</h2>
      <p>
        Für die Nutzung brauchen Sie ein Konto mit E-Mail-Adresse. Ohne können Sie Belegfluss nicht
        nutzen. Die Einwilligung nach Abschnitt 7 ist freiwillig.
      </p>

      <h2>13. Sicherheit</h2>
      <ul>
        <li>Die Übertragung ist verschlüsselt (TLS), ebenso die Speicherung.</li>
        <li>Die Rechenzentren stehen in der EU.</li>
        <li>Zugriff gibt es nur nach Anmeldung und nur auf Ihre eigene Organisation; das wird automatisch getestet.</li>
        <li>Zwischen unseren Diensten gibt es keine gespeicherten Passwörter oder Schlüssel.</li>
        <li>Protokolle enthalten keine Beleginhalte.</li>
      </ul>

      <h2>14. Änderungen</h2>
      <p>
        Ändert sich diese Erklärung, steht oben ein neues Datum. Bei wesentlichen Änderungen bitten wir
        Sie in der App erneut um Zustimmung.
      </p>
    </>
  );
}
