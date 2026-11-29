"""WWL-TV New Orleans TEGNA field projection from a public capture, not executed JS.

The fixture keeps the page's initial_tracking_script identity tag and, verbatim,
every weather-10-day and weather-hourly row's day/date/hour/temperature field
elements in source order. Icons, templates, scripts and other page content were
removed; the capture SHA-256 identifies the complete raw page. No live network
or machine-local fixture path is required.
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

SOURCE_ID = 'src_local_wwl_weather'
# Captured 2026-11-29 04:04:16 UTC (Sat 22:04 CST) from https://www.wwltv.com/weather.
# The late-evening page has already dropped Saturday from its 10-day rows (Sun Nov 29 -
# Mon Dec 07); hourly rows start at 10 PM Sat and rise overnight (warm advection).
CAPTURE_SHA256 = '24a7c57ae5e2890cd62b54e5a322e6ef813f0a496139cc9c967b3a6bfa006bfc'
CAPTURE_BYTES = 232848
FETCHED_AT = datetime.fromisoformat('2026-11-29T04:04:16+00:00')
FIXTURE_SHA256 = '2963ad42c643e95a2737d2146985ef9320dc0d55a4a41cde508aeccd38c2f4b8'
PAGE = (
    '<script id="initial_tracking_script" data-tag-manager="gtm" data-call-letters="WWL" data-canonical-url="https://www.wwltv.com/weather" data-market="New Orleans, LA" data-page-type="subindex" data-product="desktop" data-platform="desktop"></script>\n'
    '<div data-module="weather-10-day"><div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Sun</span><span class="weather-10-day__date weather-10-day__date_visible_true">Nov 29</span><div class="weather-10-day__temperature-high">73</div><div class="weather-10-day__temperature-low">50</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Mon</span><span class="weather-10-day__date weather-10-day__date_visible_true">Nov 30</span><div class="weather-10-day__temperature-high">59</div><div class="weather-10-day__temperature-low">48</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Tue</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 01</span><div class="weather-10-day__temperature-high">63</div><div class="weather-10-day__temperature-low">52</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Wed</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 02</span><div class="weather-10-day__temperature-high">70</div><div class="weather-10-day__temperature-low">59</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Thu</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 03</span><div class="weather-10-day__temperature-high">75</div><div class="weather-10-day__temperature-low">64</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Fri</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 04</span><div class="weather-10-day__temperature-high">76</div><div class="weather-10-day__temperature-low">62</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Sat</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 05</span><div class="weather-10-day__temperature-high">71</div><div class="weather-10-day__temperature-low">61</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Sun</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 06</span><div class="weather-10-day__temperature-high">71</div><div class="weather-10-day__temperature-low">59</div></div>\n'
    '<div class="weather-10-day__row"><span class="weather-10-day__day weather-10-day__day_visible_true">Mon</span><span class="weather-10-day__date weather-10-day__date_visible_true">Dec 07</span><div class="weather-10-day__temperature-high">71</div><div class="weather-10-day__temperature-low">59</div></div></div>\n'
    '<div data-module="weather-hourly"><div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">10 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sat</span><div class="weather-hourly__temperature-high">60&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">11 PM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sat</span><div class="weather-hourly__temperature-high">61&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">12 AM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">61&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">1 AM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">62&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">2 AM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">63&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">3 AM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">64&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">4 AM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">65&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">5 AM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">66&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">6 AM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">66&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">7 AM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">66&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">8 AM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">68&deg;</div></div>\n'
    '<div class="weather-hourly__row"><span class="weather-hourly__hour weather-hourly__hour_visible_true">9 AM</span><span class="weather-hourly__day weather-hourly__day_visible_true">Sun</span><div class="weather-hourly__temperature-high">70&deg;</div></div></div>'
)


class WwlNewOrleansTegnaTests(unittest.TestCase):
    def parse(self, target, kind, **overrides):
        options = {'city': 'New Orleans', 'target_date': target, 'measurement_kind': kind,
                   'timezone_name': 'America/Chicago', 'fetched_at': FETCHED_AT, **overrides}
        return parse_tegna_daily(PAGE, **options)

    def test_fixture_is_the_pinned_projection(self):
        self.assertEqual(hashlib.sha256(PAGE.encode('utf-8')).hexdigest(), FIXTURE_SHA256)

    def test_captured_high_uses_the_month_day_and_weekday_row(self):
        for target, expected, label in (('2026-11-29', 73, 'Nov 29'), ('2026-11-30', 59, 'Nov 30'),
                                        ('2026-12-01', 63, 'Dec 01'), ('2026-12-07', 71, 'Dec 07')):
            with self.subTest(target=target):
                parsed = self.parse(target, 'high')
                self.assertEqual(parsed['high'], expected)
                self.assertIsNone(parsed['low'])
                self.assertEqual(parsed['raw_forecast']['date'], label)
                self.assertEqual(parsed['period_start'], target + 'T00:00:00-06:00')
                self.assertEqual(parsed['forecast_type'], 'local_date_labelled_high_predictor')
                self.assertEqual(parsed['location']['market'], 'New Orleans, LA')
                self.assertEqual(parsed['location']['ianaTimeZone'], 'America/Chicago')
                self.assertFalse(parsed['full_day_measurement_equivalent'])

    def test_captured_low_is_the_same_day_hourly_point_minimum(self):
        # Sunday's 12 AM - 9 AM CST points; the displayed daily low (50) is not used.
        parsed = self.parse('2026-11-29', 'low')
        self.assertEqual(parsed['low'], 61)
        self.assertIsNone(parsed['high'])
        self.assertEqual(parsed['period_start'], '2026-11-29T00:00:00-06:00')
        self.assertEqual(parsed['period_end'], '2026-11-29T09:00:00-06:00')
        self.assertEqual(parsed['forecast_type'], 'local_partial_day_hourly_minimum_predictor')
        self.assertEqual(parsed['raw_forecast']['daily_low_period_status'], 'unverified_not_used')
        self.assertEqual(len(parsed['raw_forecast']['hourly_points']), 10)
        # Saturday keeps only its remaining 10 PM and 11 PM points.
        late = self.parse('2026-11-28', 'low')
        self.assertEqual(late['low'], 60)
        self.assertEqual((late['period_start'], late['period_end']),
                         ('2026-11-28T22:00:00-06:00', '2026-11-28T23:00:00-06:00'))

    def test_refuses_other_city_zone_stale_clock_and_dates_outside_the_capture(self):
        for target, kind, overrides, reason in (
                ('2026-11-29', 'high', {'city': 'Metairie'}, 'source_forecast_city_mismatch'),
                ('2026-11-29', 'high', {'timezone_name': 'America/New_York'}, 'source_forecast_timezone_mismatch'),
                # The evening page no longer lists Saturday: no other row is substituted.
                ('2026-11-28', 'high', {}, 'target_date_not_in_source_forecast'),
                ('2026-11-27', 'high', {}, 'target_date_not_in_source_forecast'),
                ('2026-12-08', 'high', {}, 'target_date_not_in_source_forecast'),
                ('2026-11-30', 'low', {}, 'target_date_missing_low_forecast_period'),
                ('2026-11-29', 'low', {'fetched_at': datetime.fromisoformat('2026-11-29T08:04:16+00:00')},
                 'source_hourly_forecast_clock_ambiguous')):
            with self.subTest(reason=reason, target=target), self.assertRaisesRegex(LocalForecastUnavailable, reason):
                self.parse(target, kind, **overrides)

    def test_registry_dispatches_wwl_through_the_tegna_adapter(self):
        registry = WeatherRegistry.from_file()
        source = next(s for s in registry.collection_sources('New Orleans') if s['source_id'] == SOURCE_ID)
        self.assertEqual(source['city_id'], 'new_orleans_la')
        self.assertEqual(source['timezone'], 'America/Chicago')
        self.assertEqual(source['collection_adapter'], 'tegna_public_html_v1')
        self.assertIsNone(source.get('collection_blocker'))
        self.assertEqual((source['status'], source['trust_score'], source['verified']), ('watch_only', 0, False))
        with tempfile.TemporaryDirectory() as root, httpx.Client(
                transport=httpx.MockTransport(lambda request: httpx.Response(200, text=PAGE))) as client:
            store = WeatherCaptureStore(storage_root=root)
            feed = weather_pro.LocalForecastFeed(client, capture_store=store)
            for kind, expected in (('high', 73), ('low', 61)):
                with self.subTest(kind=kind):
                    with patch.object(weather_pro, 'datetime', wraps=datetime) as clock:
                        clock.now.return_value = FETCHED_AT
                        snapshot = feed.get_forecast(source, target_date='2026-11-29', measurement_kind=kind)
                    self.assertTrue(snapshot.scoreable_forecast, snapshot.availability_reason)
                    self.assertEqual(snapshot.high_temp_f if kind == 'high' else snapshot.low_temp_f, expected)
                    self.assertEqual(snapshot.source_details['forecast_query_url'], 'https://www.wwltv.com/weather')
                    self.assertIs(snapshot.source_details['full_day_measurement_equivalent'], False)
                    self.assertEqual(store.read_verified(snapshot.source_details['capture']).decode('utf-8'), PAGE)


if __name__ == '__main__':
    unittest.main()
