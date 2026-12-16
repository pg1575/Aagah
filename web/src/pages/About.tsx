import { Link } from 'react-router-dom'
import { Page } from '../components/Layout'
import { useApp } from '../lib/app'

export default function About() {
  const { t } = useApp()
  return (
    <Page title={t('how_works')} narrow>
      <h1>{t('how_works')}</h1>
      <p style={{ marginTop: '.6rem', fontSize: '1.1rem' }}>{t('about_lede')}</p>
      <section className="section">
        <h2>{t('about_numbers')}</h2>
        <ul className="dnotes" style={{ color: 'var(--ink)', fontSize: '1rem' }}>
          <li><b>{t('about_rain_b')}</b> {t('about_rain')}</li>
          <li><b>{t('about_heat_b')}</b> {t('about_heat')}</li>
          <li><b>{t('about_fc_b')}</b> {t('about_fc')}</li>
          <li><b>{t('about_warn_b')}</b> {t('about_warn')}</li>
          <li><b>{t('about_places_b')}</b> {t('about_places')}</li>
        </ul>
      </section>
      <section className="section">
        <h2>{t('about_cannot')}</h2>
        <ul className="dnotes" style={{ color: 'var(--ink)', fontSize: '1rem' }}>
          <li>{t('about_c1')}</li>
          <li>{t('about_c2')}</li>
          <li>{t('about_c3')}</li>
          <li>{t('about_c4')}</li>
        </ul>
      </section>
      <section className="section">
        <h2>{t('about_data')}</h2>
        <p>{t('about_data_a')} <Link to="/account">{t('trip_your_account')}</Link>{t('about_data_b')}</p>
      </section>
      <section className="section">
        <h2>{t('about_emerg')}</h2>
        <p>{t('about_emerg_p')} <Link to="/sos">{t('about_open_sos')}</Link>.</p>
      </section>
    </Page>
  )
}
