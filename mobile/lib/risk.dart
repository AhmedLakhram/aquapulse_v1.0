/// EcoAlert AI — météo du jour par gouvernorat (Open-Meteo) et indice de risque expliqué.
/// Même calcul que le site (frontend/assets/ai.js) : des règles pondérées et transparentes, pas un modèle
/// entraîné. Le résultat est un INDICE de 0 à 100, jamais une probabilité ni un événement confirmé.
///
/// Différence voulue avec le site : si Open-Meteo ne répond pas, l'application n'invente pas de météo ;
/// l'indice est alors calculé avec les seuls incidents en cours, et l'écran le dit.
library;

import 'dart:convert';

import 'package:http/http.dart' as http;

import 'i18n.dart';
import 'models.dart';

class Weather {
  final double? temp, tmax, tmin, gust, rain;
  final int? code;
  const Weather({this.temp, this.tmax, this.tmin, this.gust, this.rain, this.code});
}

class Gov {
  final String name;
  final double lat, lng;
  const Gov(this.name, this.lat, this.lng);
}

class Factor {
  final String label, detail;
  final int pts;
  const Factor(this.label, this.pts, this.detail);
}

class Risk {
  final String gov, net, level;
  final int score;
  final List<Factor> factors;
  const Risk(this.gov, this.net, this.score, this.level, this.factors);
}

const _openMeteo = 'https://api.open-meteo.com/v1/forecast';
Map<String, Weather>? _cache;
DateTime? _cacheAt;

/// Météo du jour par gouvernorat ; null si Open-Meteo ne répond pas (pas de valeur simulée).
Future<Map<String, Weather>?> fetchWeather(List<Gov> govs, {http.Client? client}) async {
  if (_cache != null && DateTime.now().difference(_cacheAt!) < const Duration(minutes: 30)) return _cache;
  final u = Uri.parse(_openMeteo).replace(queryParameters: {
    'latitude': govs.map((g) => g.lat).join(','),
    'longitude': govs.map((g) => g.lng).join(','),
    'current': 'temperature_2m,weather_code,wind_gusts_10m',
    'daily': 'temperature_2m_max,temperature_2m_min,precipitation_sum,wind_gusts_10m_max',
    'timezone': 'Africa/Tunis',
    'forecast_days': '1',
  });
  try {
    final r = await (client ?? http.Client()).get(u).timeout(const Duration(seconds: 10));
    if (r.statusCode != 200) return null;
    final j = jsonDecode(utf8.decode(r.bodyBytes));
    final list = j is List ? j : [j];
    final out = <String, Weather>{};
    for (var k = 0; k < govs.length && k < list.length; k++) {
      final c = (list[k]['current'] ?? {}) as Map;
      final d = (list[k]['daily'] ?? {}) as Map;
      double? day0(String key) => ((d[key] as List?)?.firstOrNull as num?)?.toDouble();
      final g1 = (c['wind_gusts_10m'] as num?)?.toDouble() ?? 0, g2 = day0('wind_gusts_10m_max') ?? 0;
      out[govs[k].name] = Weather(
        temp: (c['temperature_2m'] as num?)?.toDouble(),
        tmax: day0('temperature_2m_max'),
        tmin: day0('temperature_2m_min'),
        gust: g1 > g2 ? g1 : g2,
        rain: day0('precipitation_sum') ?? 0,
        code: (c['weather_code'] as num?)?.toInt(),
      );
    }
    _cache = out;
    _cacheAt = DateTime.now();
    return out;
  } catch (_) {
    return null;
  }
}

String _n(double? v) => v == null ? '?' : '${v.round()}';

/// Indice de risque d'un réseau dans un gouvernorat (règles identiques au site).
Risk assess(String gov, String net, Weather? w, List<Incident> incidents, {DateTime? now}) {
  final t = (now ?? DateTime.now()).millisecondsSinceEpoch;
  final f = <Factor>[];
  void add(String label, int pts, String detail) {
    if (pts > 0) f.add(Factor(label, pts, detail));
  }

  if (w != null) {
    final tmax = w.tmax ?? w.temp, tmin = w.tmin ?? w.temp, gust = w.gust ?? 0, rain = w.rain ?? 0;
    final storm = (w.code ?? 0) >= 95;
    if (net == 'elec') {
      if (tmax != null && tmax >= 40) {
        add(tr('rf_heat_strong'), 35, tr('rd_elec_heat40', {'t': _n(tmax)}));
      } else if (tmax != null && tmax >= 36) {
        add(tr('rf_heat'), 25, tr('rd_elec_heat36', {'t': _n(tmax)}));
      } else if (tmax != null && tmax >= 32) {
        add(tr('rf_heat_mod'), 12, tr('rd_elec_heat32', {'t': _n(tmax)}));
      }
      if (tmin != null && tmin <= 3) add(tr('rf_cold'), 10, tr('rd_elec_cold', {'t': _n(tmin)}));
      if (gust >= 75) {
        add(tr('rf_gust_violent'), 30, tr('rd_gust_lines', {'g': _n(gust)}));
      } else if (gust >= 55) {
        add(tr('rf_gust_strong'), 18, tr('rd_gust', {'g': _n(gust)}));
      } else if (gust >= 40) {
        add(tr('rf_wind'), 8, tr('rd_gust', {'g': _n(gust)}));
      }
      if (storm) add(tr('rf_storm'), 25, tr('rd_elec_storm'));
      if (rain >= 20) {
        add(tr('rf_rain_heavy'), 15, tr('rd_rain', {'r': _n(rain)}));
      } else if (rain >= 8) {
        add(tr('rf_rain'), 7, tr('rd_rain', {'r': _n(rain)}));
      }
    } else {
      if (tmax != null && tmax >= 38) {
        add(tr('rf_heat_strong'), 28, tr('rd_water_heat38', {'t': _n(tmax)}));
      } else if (tmax != null && tmax >= 34) {
        add(tr('rf_heat'), 18, tr('rd_water_heat34', {'t': _n(tmax)}));
      } else if (tmax != null && tmax >= 30) {
        add(tr('rf_heat_mod'), 8, tr('rd_max', {'t': _n(tmax)}));
      }
      if (tmin != null && tmin <= 0) add(tr('rf_frost'), 15, tr('rd_water_frost', {'t': _n(tmin)}));
      if (rain >= 25) {
        add(tr('rf_rain_heavy'), 22, tr('rd_water_rain', {'r': _n(rain)}));
      } else if (rain >= 10) {
        add(tr('rf_rain'), 10, tr('rd_rain', {'r': _n(rain)}));
      }
      if (storm) add(tr('rf_storm'), 10, tr('rd_water_storm'));
    }
  }
  final here = incidents.where((i) => i.gov == gov && i.net == net && !i.isForecast && i.isOpen).toList();
  final recent = here.where((i) => t - i.createdAt <= 72 * 3600000).length;
  final fresh = here.where((i) => i.src == 'citizen' && t - i.createdAt <= 6 * 3600000).length;
  if (recent > 0) add(tr('rf_active'), recent * 8 > 24 ? 24 : recent * 8, tr('rd_active', {'n': '$recent'}));
  if (fresh > 0) add(tr('rf_fresh'), fresh * 4 > 12 ? 12 : fresh * 4, tr('rd_fresh', {'n': '$fresh'}));
  final score = (5 + f.fold<int>(0, (s, x) => s + x.pts)).clamp(0, 100);
  f.sort((a, b) => b.pts.compareTo(a.pts));
  return Risk(gov, net, score, score >= 60 ? 'high' : score >= 35 ? 'mid' : 'low', f);
}
