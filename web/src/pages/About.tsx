import { Link } from 'react-router-dom'
import { Page } from '../components/Layout'

export default function About() {
  return (
    <Page title="How Aagah works" narrow>
      <h1>How Aagah works</h1>
      <p style={{ marginTop: '.6rem', fontSize: '1.1rem' }}>Aagah (आगाह) means forewarned. It tells you what your trip week usually brings, what is forecast, and what the authorities are warning about, then plans around it.</p>
      <section className="section">
        <h2>Where the numbers come from</h2>
        <ul className="dnotes" style={{ color: 'var(--ink)', fontSize: '1rem' }}>
          <li><b>Rain:</b> India Meteorological Department (IMD) daily gridded rainfall, 0.25° (about 25 km), 2000–2025. A rainy day has 2.5 mm or more; heavy rain is 64.5 mm or more in a day, as IMD defines them.</li>
          <li><b>Heat and cold:</b> IMD daily gridded maximum and minimum temperature, 1° (about 100 km), 2000–2025. We count weeks with a day at 40 °C or more, and nights at 5 °C or colder.</li>
          <li><b>Forecast:</b> Open-Meteo, which combines ECMWF, GFS and other weather models, 16 days ahead.</li>
          <li><b>Warnings:</b> NDMA’s SACHET system, which carries official alerts from IMD, CWC, GSI, INCOIS and state disaster authorities in the Common Alerting Protocol.</li>
          <li><b>Places:</b> Wikidata (how many Wikipedia editions cover a place tells us how well known it is), GeoNames for PIN codes, post offices and elevation, OpenStreetMap for maps, roads, and the hospitals, clinics, pharmacies, police and fire stations near you (© OpenStreetMap contributors, ODbL).</li>
        </ul>
      </section>
      <section className="section">
        <h2>What it cannot tell you</h2>
        <ul className="dnotes" style={{ color: 'var(--ink)', fontSize: '1rem' }}>
          <li>The year’s figures are climatology: what usually happens, not what will happen. Use the forecast and warnings in the last two weeks.</li>
          <li>A 25 km grid smooths out local extremes. Cloudbursts in a single valley can be missed.</li>
          <li>Road times are estimates. Hill roads close after landslides; check the state’s road status before you leave.</li>
          <li>Aagah does not give medical advice. Ask your doctor about medicines, especially for altitude, children and older travellers.</li>
        </ul>
      </section>
      <section className="section">
        <h2>Your data</h2>
        <p>We keep your email, trips, emergency contacts and check-ins to run the service, and nothing else. No AI model sees your data. You can delete your account and everything in it from <Link to="/account">your account</Link>.</p>
      </section>
      <section className="section">
        <h2>In an emergency</h2>
        <p>Call 112. Aagah is a planning tool, not an emergency service. <Link to="/sos">Open the SOS screen</Link>.</p>
      </section>
    </Page>
  )
}
