# Local browser verification

Checked in a fresh headless Chrome context at 1440 × 1000 and 390 × 844 using isolated temporary QA stores. No Supabase or payment-provider account was contacted by these UI checks.

- Main screen screenshots captured from the running application.
- Architecture and Compare pages opened; light/dark toggle checked.
- Phone comparison page had no horizontal document overflow.
- Before and after images use matching viewports; baseline screenshot is a new comparison artifact, not historic evidence.
- No uncaught page JavaScript errors in the checked flows.
- Signed in as the sample instructor, opened Pipeline and verified real seeded run rows.
- Captured pipeline and overview at desktop and phone widths.

Automated service tests separately cover mocked upstream success/failure; these screenshots do not demonstrate a live provider transaction. Repeat browser checks against your own configured Supabase project before defense.
