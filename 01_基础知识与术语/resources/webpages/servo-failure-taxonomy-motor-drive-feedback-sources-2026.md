# Motor, drive and feedback taxonomy — source notes (2026-12-09)

## IEC rotating-machine insulation

1. **IEC 60034-18-41:2014+A1:2019**, Type I partial-discharge-free insulation systems used in converter-fed rotating machines. Official record: https://webstore.iec.ch/en/publication/65356 . The IEC catalogue describes qualification and quality-control tests for insulation systems exposed to voltage-source PWM converter supply. This is an insulation-system qualification standard, not a generic field troubleshooting table.
2. **IEC 60034-18-42:2017+A1:2020**, Type II partial-discharge-resistant insulation systems used in converter-fed rotating machines. Official record: https://webstore.iec.ch/en/publication/67486 . The catalogue describes insulation systems expected to experience and withstand partial-discharge activity in service and their electrical qualification tests. Keep Type I and Type II scopes separate.
3. **IEC 60034-27-4:2018**, insulation resistance and polarization index measurement. Official record: https://webstore.iec.ch/en/publication/31645 . The catalogue describes recommended test procedures for stator/rotor winding insulation and states applicability to fully processed low/high voltage AC/DC rotating machines rated 750 W or higher. This scope limitation matters when considering small servo motors.

## Drive-system and encoder scope

4. **IEC 61800-5-1:2022**, electrical, thermal, fire, mechanical, energy and other relevant hazards for adjustable-speed electrical power drive systems and their elements. Official record: https://webstore.iec.ch/en/publication/62103 . It does not cover the driven equipment itself except interface requirements. The current catalogue includes corrigenda through 2025-12.
5. **IEC 61800-5-3:2021**, functional, electrical and environmental requirements for safety-related encoders (Encoder(SR)). Official record: https://webstore.iec.ch/en/publication/28614 . This applies when functional safety is claimed for an encoder; it does not turn a conventional feedback encoder into a safety-rated device.

## Product-level diagnosis examples

6. **Rockwell Automation Kinetix 6000 Multi-axis Servo Drives User Manual**, publication 2094-UM001M-EN-P, December 2022. Official manual: https://literature.rockwellautomation.com/idc/groups/literature/documents/um/2094-um001_-en-p.pdf . Troubleshooting table p.135 identifies E07 motor feedback loss, E20 motor encoder state error/illegal transition, E09 bus undervoltage and E10 bus overvoltage. The table gives possible causes/checks; those possibilities are not proof of an event's root cause. Restrict mappings to the manual's Kinetix 6000 applicability.
7. **Renishaw RESOLUTE Functional Safety absolute optical encoder system**. Installation guide: https://www.renishaw.com/media/pdf/en/a7734f8231514a6ea68a02f958d4824f.pdf ; data sheet/diagnostics: https://www.renishaw.com/resourcecentre/download/%288a82e17fae1b46118c029a0c0f9594f4%29?userLanguage=en . The installation guide discusses cable wear/damage, scale contamination/damage and installation conditions; the data sheet describes optional diagnostics for position, signal strength, signal-strength graph and configuration. These details are specific to the named product family.

## Application boundary

The sources support classification vocabulary and example diagnostic distinctions only. They do not prove the presence of a defect in any user system, establish a root cause, prescribe universal alarm reset behavior, set acceptance thresholds for every servo motor/encoder, or demonstrate functional-safety compliance. Only short bibliographic summaries and official links are retained; copyrighted documents are not reproduced.
