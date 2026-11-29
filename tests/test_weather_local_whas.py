"""WHAS11 Louisville TEGNA field projection from a public capture, not executed JS.

The fixture keeps the page's initial_tracking_script identity tag and, verbatim,
every weather-10-day and weather-hourly row's day/date/hour/temperature field
elements in source order. Icons, templates, scripts and other page content were
removed; the capture SHA-256 identifies the complete raw page. No live network
or machine-local fixture path is required.

Identity note: WHAS's tracking tag reads data-market="Louisville, TX" (twice on
the page). The same capture's header weather city reads "Louisville, KY", its
headline/keywords read "Louisville, Kentucky", and its canonical URL and call
letters are whas11.com / WHAS. The TEGNA parser compares only the market's city
name (as for every TEGNA source) and binds the registry's America/New_York zone;
the tag's state suffix is preserved verbatim in location.market for audit.
"""
from datetime import datetime
import hashlib
import tempfile
import unittest
from unittest.mock import patch

import httpx

from bot.feeds import weather_pro
from bot.feeds.weather_capture_store import WeatherCaptureStore
from bot.feeds.weather_local import LocalForecastUnavailable
from bot.feeds.weather_local_tegna import parse_tegna_daily
from bot.weather.registry import WeatherRegistry

SOURCE_ID = 'src_local_whas_weather'
# Captured 2026-11-29 16:03:29 UTC (Sun 11:03 EST) from https://www.whas11.com/weather.
# 10-day rows run Sun Nov 29 - Tue Dec 08; hourly rows start at 11 AM Sun and end 10 PM Sun.
CAPTURE_SHA256 = 'a9bb3e7446341dfacf0f92316fdd7f865bbf09666792592b270a76a818247a86'
CAPTURE_BYTES = 227864
FETCHED_AT = datetime.fromisoformat('2026-11-29T16:03:29+00:00')
FIXTURE_SHA256 = '34f83f1559db9162c2ac2715fff936f6891b7a256e8dc3bf917c392461e824b3'
PAGE = (
    '<script id="initial_tracking_script" data-tag-manager="gtm" data-call-letters="WHAS" data-canonical-url="https://www.whas11.com/weather" data-market="Louisville, TX" data-page-type="subindex" data-product="desktop" data-platform="desktop"></script>\n'
    '<div data-module="weather-10-day"><div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Sun</span><span class="weather-10-day__date weather-10-day__date_visible_true">Nov 29</span><div class="weather-10-day__temperature-high">56</div><div class="weather-10-day__temperature-low">38</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Mon</span><span class="weather-10-day__date weather-10-day__date_visible_true">Nov 30</span><div class="weather-10-day__temperature-high">47</div><div class="weather-10-day__temperature-low">31</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Tue</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 01</span><div class="weather-10-day__temperature-high">52</div><div class="weather-10-day__temperature-low">36</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Wed</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 02</span><div class="weather-10-day__temperature-high">60</div><div class="weather-10-day__temperature-low">44</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Thu</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 03</span><div class="weather-10-day__temperature-high">64</div><div class="weather-10-day__temperature-low">48</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Fri</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 04</span><div class="weather-10-day__temperature-high">66</div><div class="weather-10-day__temperature-low">49</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Sat</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 05</span><div class="weather-10-day__temperature-high">57</div><div class="weather-10-day__temperature-low">41</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Sun</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 06</span><div class="weather-10-day__temperature-high">55</div><div class="weather-10-day__temperature-low">36</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Mon</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 07</span><div class="weather-10-day__temperature-high">52</div><div class="weather-10-day__temperature-low">40</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Tue</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 08</span><div class="weather-10-day__temperature-high">50</div><div class="weather-10-day__temperature-low">36</div></div></div>\n'
    '<div data-module="weather-hourly"><div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">11 AM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">51&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">12 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">52&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">1 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">52&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">2 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">53&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">3 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">55&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">4 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">56&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">5 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">56&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">6 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">56&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">7 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">56&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">8 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">56&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">9 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">55&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">10 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">53&deg;</div></div></div>'
)


class WhasLouisvilleTegnaTests(unittest.TestCase):
    def parse(self, target, kind, **overrides):
        options = {'city': 'Louisville', 'target_date': target, 'measurement_kind': kind,
                   'timezone_name': 'America/New_York', 'fetched_at': FETCHED_AT, **overrides}
        return parse_tegna_daily(PAGE, **options)

    def test_fixture_is_the_pinned_projection(self):
        self.assertEqual(hashlib.sha256(PAGE.encode('utf-8')).hexdigest(), FIXTURE_SHA256)

    def test_captured_high_uses_the_month_day_and_weekday_row(self):
        for target, expected, label in (('2026-11-29', 56, 'Nov 29'), ('2026-11-30', 47, 'Nov 30'),
                                        ('2026-12-01', 52, 'Dec 01'), ('2026-12-08', 50, 'Dec 08')):
            with self.subTest(target=target):
                parsed = self.parse(target, 'high')
                self.assertEqual(parsed['high'], expected)
                self.assertIsNone(parsed['low'])
                self.assertEqual(parsed['raw_forecast']['date'], label)
                self.assertEqual(parsed['period_start'], target + 'T00:00:00-05:00')
                self.assertEqual(parsed['forecast_type'], 'local_date_labelled_high_predictor')
                self.assertEqual(parsed['location']['city'], 'Louisville')
                # The source's own tag text is kept verbatim, state suffix included.
                self.assertEqual(parsed['location']['market'], 'Louisville, TX')
                self.assertEqual(parsed['location']['ianaTimeZone'], 'America/New_York')
                self.assertFalse(parsed['full_day_measurement_equivalent'])

    def test_captured_low_is_the_same_day_hourly_point_minimum(self):
        # Sunday's 11 AM - 10 PM EST points only; the displayed daily low (38) is not used.
        parsed = self.parse('2026-11-29', 'low')
        self.assertEqual(parsed['low'], 51)
        self.assertIsNone(parsed['high'])
        self.assertEqual(parsed['period_start'], '2026-11-29T11:00:00-05:00')
        self.assertEqual(parsed['period_end'], '2026-11-29T22:00:00-05:00')
        self.assertEqual(parsed['forecast_type'], 'local_partial_day_hourly_minimum_predictor')
        self.assertEqual(parsed['raw_forecast']['daily_low_period_status'], 'unverified_not_used')
        self.assertEqual(len(parsed['raw_forecast']['hourly_points']), 12)

    def test_refuses_other_city_zone_stale_clock_and_dates_outside_the_capture(self):
        for target, kind, overrides, reason in (
                ('2026-11-29', 'high', {'city': 'Lexington'}, 'source_forecast_city_mismatch'),
                # A Texas (Central) zone is refused: only the registry zone is bound.
                ('2026-11-29', 'high', {'timezone_name': 'America/Chicago'}, 'source_forecast_timezone_mismatch'),
                ('2026-11-28', 'high', {}, 'target_date_not_in_source_forecast'),
                ('2026-12-09', 'high', {}, 'target_date_not_in_source_forecast'),
                ('2026-11-30', 'low', {}, 'target_date_missing_low_forecast_period'),
                ('2026-11-29', 'low', {'fetched_at': datetime.fromisoformat('2026-11-29T20:03:29+00:00')},
                 'source_hourly_forecast_clock_ambiguous')):
            with self.subTest(reason=reason, target=target), self.assertRaisesRegex(LocalForecastUnavailable, reason):
                self.parse(target, kind, **overrides)

    def test_registry_dispatches_whas_through_the_tegna_adapter(self):
        registry = WeatherRegistry.from_file()
        source = next(s for s in registry.collection_sources('Louisville') if s['source_id'] == SOURCE_ID)
        self.assertEqual(source['city_id'], 'louisville_ky')
        self.assertEqual(source['timezone'], 'America/New_York')
        self.assertEqual(source['collection_adapter'], 'tegna_public_html_v1')
        self.assertIsNone(source.get('collection_blocker'))
        self.assertEqual((source['status'], source['trust_score'], source['verified']), ('watch_only', 0, False))
        with tempfile.TemporaryDirectory() as root, httpx.Client(
                transport=httpx.MockTransport(lambda request: httpx.Response(200, text=PAGE))) as client:
            store = WeatherCaptureStore(storage_root=root)
            feed = weather_pro.LocalForecastFeed(client, capture_store=store)
            for kind, expected in (('high', 56), ('low', 51)):
                with self.subTest(kind=kind):
                    with patch.object(weather_pro, 'datetime', wraps=datetime) as clock:
                        clock.now.return_value = FETCHED_AT
                        snapshot = feed.get_forecast(source, target_date='2026-11-29', measurement_kind=kind)
                    self.assertTrue(snapshot.scoreable_forecast, snapshot.availability_reason)
                    self.assertEqual(snapshot.high_temp_f if kind == 'high' else snapshot.low_temp_f, expected)
                    self.assertEqual(snapshot.source_details['forecast_query_url'], 'https://www.whas11.com/weather')
                    self.assertIs(snapshot.source_details['full_day_measurement_equivalent'], False)
                    self.assertEqual(store.read_verified(snapshot.source_details['capture']).decode('utf-8'), PAGE)


if __name__ == '__main__':
    unittest.main()
