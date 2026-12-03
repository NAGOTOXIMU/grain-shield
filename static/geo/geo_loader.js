/**
 * Grain Shield GeoJSON Asset Loader
 * 负责加载海陆一体化全国地图、四大海域子海区与港口数据，以及省/市级下钻 GeoJSON。
 * 优先使用 /static/geo/ 本地离线资产，缺失省市自动降级请求阿里云 DataV GeoAtlas 接口，
 * 并在加载上级 GeoJSON 时动态缓存子区域 adcode，支持全国任意省市流畅下钻。
 */
(function (global) {
  'use strict';

  const SEA_NAMES = ['渤海海域', '黄海海域', '东海海域', '南海海域'];

  const SUB_SEA_TO_SEA = {
    '辽东湾': '渤海海域',
    '渤海海峡': '渤海海域',
    '黄海北部': '黄海海域',
    '黄海南部': '黄海海域',
    '东海北部': '东海海域',
    '东海南部': '东海海域',
    '南海北部': '南海海域',
    '南海中部': '南海海域'
  };

  // 全部 34 个省级行政区标准名称 -> 6 位行政区划代码
  const PROVINCE_ADCODE = {
    '北京市': '110000',
    '天津市': '120000',
    '河北省': '130000',
    '山西省': '140000',
    '内蒙古自治区': '150000',
    '辽宁省': '210000',
    '吉林省': '220000',
    '黑龙江省': '230000',
    '上海市': '310000',
    '江苏省': '320000',
    '浙江省': '330000',
    '安徽省': '340000',
    '福建省': '350000',
    '江西省': '360000',
    '山东省': '370000',
    '河南省': '410000',
    '湖北省': '420000',
    '湖南省': '430000',
    '广东省': '440000',
    '广西壮族自治区': '450000',
    '海南省': '460000',
    '重庆市': '500000',
    '四川省': '510000',
    '贵州省': '520000',
    '云南省': '530000',
    '西藏自治区': '540000',
    '陕西省': '610000',
    '甘肃省': '620000',
    '青海省': '630000',
    '宁夏回族自治区': '640000',
    '新疆维吾尔自治区': '650000',
    '台湾省': '710000',
    '香港特别行政区': '810000',
    '澳门特别行政区': '820000'
  };

  // 常用重点地级市及示范链节点城市 6 位 adcode 映射
  const CITY_ADCODE = {
    // 黑龙江省
    '哈尔滨市': '230100',
    '齐齐哈尔市': '230200',
    '鸡西市': '230300',
    '鹤岗市': '230400',
    '双鸭山市': '230500',
    '大庆市': '230600',
    '伊春市': '230700',
    '佳木斯市': '230800',
    '七台河市': '230900',
    '牡丹江市': '231000',
    '黑河市': '231100',
    '绥化市': '231200',
    '大兴安岭地区': '232700',
    // 内蒙古自治区
    '呼和浩特市': '150100',
    '包头市': '150200',
    '乌海市': '150300',
    '赤峰市': '150400',
    '通辽市': '150500',
    '鄂尔多斯市': '150600',
    '呼伦贝尔市': '150700',
    '巴彦淖尔市': '150800',
    '乌兰察布市': '150900',
    '兴安盟': '152200',
    '锡林郭勒盟': '152500',
    '阿拉善盟': '152900',
    // 辽宁省
    '沈阳市': '210100',
    '大连市': '210200',
    '鞍山市': '210300',
    '抚顺市': '210400',
    '本溪市': '210500',
    '丹东市': '210600',
    '锦州市': '210700',
    '营口市': '210800',
    '阜新市': '210900',
    '辽阳市': '211000',
    '盘锦市': '211100',
    '铁岭市': '211200',
    '朝阳市': '211300',
    '葫芦岛市': '211400',
    // 广东省
    '广州市': '440100',
    '韶关市': '440200',
    '深圳市': '440300',
    '珠海市': '440400',
    '汕头市': '440500',
    '佛山市': '440600',
    '江门市': '440700',
    '湛江市': '440800',
    '茂名市': '440900',
    '肇庆市': '441200',
    '惠州市': '441300',
    '梅州市': '441400',
    '汕尾市': '441500',
    '河源市': '441600',
    '阳江市': '441700',
    '清远市': '441800',
    '东莞市': '441900',
    '中山市': '442000',
    '潮州市': '445100',
    '揭阳市': '445200',
    '云浮市': '445300',
    // 河南省
    '郑州市': '410100',
    '开封市': '410200',
    '洛阳市': '410300',
    '平顶山市': '410400',
    '安阳市': '410500',
    '鹤壁市': '410600',
    '新乡市': '410700',
    '焦作市': '410800',
    '濮阳市': '410900',
    '许昌市': '411000',
    '漯河市': '411100',
    '三门峡市': '411200',
    '南阳市': '411300',
    '商丘市': '411400',
    '信阳市': '411500',
    '周口市': '411600',
    '驻马店市': '411700',
    // 其他全国主要枢纽及省会城市
    '石家庄市': '130100',
    '唐山市': '130200',
    '秦皇岛市': '130300',
    '太原市': '140100',
    '长春市': '220100',
    '吉林市': '220200',
    '南京市': '320100',
    '苏州市': '320500',
    '连云港市': '320700',
    '杭州市': '330100',
    '宁波市': '330200',
    '舟山市': '330900',
    '合肥市': '340100',
    '芜湖市': '340200',
    '福州市': '350100',
    '厦门市': '350200',
    '南昌市': '360100',
    '济南市': '370100',
    '青岛市': '370200',
    '烟台市': '370600',
    '日照市': '371100',
    '武汉市': '420100',
    '长沙市': '430100',
    '南宁市': '450100',
    '防城港市': '450600',
    '海口市': '460100',
    '成都市': '510100',
    '贵阳市': '520100',
    '昆明市': '530100',
    '拉萨市': '540100',
    '西安市': '610100',
    '兰州市': '620100',
    '西宁市': '630100',
    '银川市': '640100',
    '乌鲁木齐市': '650100'
  };

  // 本地离线省级下钻 GeoJSON 映射（全部 34 省已内置于 /static/geo/provinces/<adcode>.json，0 外网依赖）
  const GEO_VER = '?v=20261203m';
  const LOCAL_PROVINCE_FILES = {};
  Object.keys(PROVINCE_ADCODE).forEach(function (provName) {
    LOCAL_PROVINCE_FILES[provName] = '/static/geo/provinces/' + PROVINCE_ADCODE[provName] + '.json' + GEO_VER;
  });

  // 本地离线市级下钻 GeoJSON 映射（已同步升级为 DataV 真实高精度行政边界）
  const LOCAL_CITY_FILES = {
    '哈尔滨市': '/static/geo/city_haerbin.json' + GEO_VER,
    '通辽市': '/static/geo/city_tongliao.json' + GEO_VER,
    '营口市': '/static/geo/city_yingkou.json' + GEO_VER,
    '广州市': '/static/geo/city_guangzhou.json' + GEO_VER,
    '郑州市': '/static/geo/city_zhengzhou.json' + GEO_VER
  };

  const CHINA_WITH_SEA_URL = '/static/geo/china_with_sea.json' + GEO_VER;
  const SEA_ZONES_URL = '/static/geo/sea_zones.json' + GEO_VER;
  const BACKEND_GEO_PROXY_BASE = '/api/v1/supply/geo';
  const DATAV_BASE_URL = 'https://geo.datav.aliyun.com/areas_v3/bound';

  // 内存缓存与并发去重表
  const jsonCache = new Map();
  const inflightMap = new Map();
  const dynamicAdcodeMap = new Map();

  function isSeaRegion(name) {
    return SEA_NAMES.indexOf(name) !== -1;
  }

  function isSubSeaRegion(name) {
    return Object.prototype.hasOwnProperty.call(SUB_SEA_TO_SEA, name);
  }

  /**
   * 从已加载的 GeoJSON FeatureCollection 中动态提取并缓存子区域 adcode
   */
  function registerAdcodes(geoJson) {
    if (!geoJson || !Array.isArray(geoJson.features)) {
      return;
    }
    for (let i = 0; i < geoJson.features.length; i += 1) {
      const props = geoJson.features[i] && geoJson.features[i].properties;
      if (!props || !props.name || props.adcode === undefined || props.adcode === null) {
        continue;
      }
      const codeStr = String(props.adcode).trim();
      if (/^\d{6}$/.test(codeStr)) {
        dynamicAdcodeMap.set(props.name, codeStr);
      }
    }
  }

  /**
   * 查询区域 6 位 adcode：优先动态缓存 -> PROVINCE_ADCODE -> CITY_ADCODE
   */
  function getAdcode(regionName) {
    if (!regionName) {
      return null;
    }
    const key = String(regionName).trim();
    if (/^\d{6}$/.test(key)) {
      return key;
    }
    if (dynamicAdcodeMap.has(key)) {
      return dynamicAdcodeMap.get(key);
    }
    if (Object.prototype.hasOwnProperty.call(PROVINCE_ADCODE, key)) {
      return PROVINCE_ADCODE[key];
    }
    if (Object.prototype.hasOwnProperty.call(CITY_ADCODE, key)) {
      return CITY_ADCODE[key];
    }
    return null;
  }

  /**
   * 带内存缓存和并发去重的 JSON Fetch
   */
  function fetchJsonCached(url, cacheKey) {
    const key = cacheKey || url;
    if (jsonCache.has(key)) {
      return Promise.resolve(jsonCache.get(key));
    }
    if (inflightMap.has(key)) {
      return inflightMap.get(key);
    }
    const promise = fetch(url, { credentials: 'same-origin' })
      .then(function (resp) {
        if (!resp.ok) {
          throw new Error('Failed to fetch GeoJSON (' + resp.status + '): ' + url);
        }
        return resp.json();
      })
      .then(function (data) {
        registerAdcodes(data);
        jsonCache.set(key, data);
        inflightMap.delete(key);
        return data;
      })
      .catch(function (err) {
        inflightMap.delete(key);
        throw err;
      });
    inflightMap.set(key, promise);
    return promise;
  }

  /**
   * 对远程拉取的 DataV GeoJSON 执行轻量级保形抽稀，避免上万顶点导致高德 WebGL 掩膜卡顿
   */
  function simplifyRingFast(ring, eps) {
    if (!Array.isArray(ring) || ring.length <= 24) return ring;
    const out = [ring[0]];
    let prev = ring[0];
    const eps2 = eps * eps;
    for (let i = 1; i < ring.length - 1; i += 1) {
      const pt = ring[i];
      const dx = pt[0] - prev[0];
      const dy = pt[1] - prev[1];
      if (dx * dx + dy * dy >= eps2) {
        out.push(pt);
        prev = pt;
      }
    }
    const last = ring[ring.length - 1];
    out.push(last);
    if (out.length < 4) return ring;
    return out;
  }

  function simplifyDataVInPlace(geoJson, adcode) {
    if (!geoJson || !Array.isArray(geoJson.features)) return;
    // 省级(xx0000)抽稀步长 0.015°，市级抽稀步长 0.004°
    const eps = String(adcode || '').endsWith('0000') ? 0.015 : 0.004;
    for (let i = 0; i < geoJson.features.length; i += 1) {
      const g = geoJson.features[i] && geoJson.features[i].geometry;
      if (!g || !Array.isArray(g.coordinates)) continue;
      if (g.type === 'Polygon') {
        g.coordinates = g.coordinates.map(function (r) { return simplifyRingFast(r, eps); });
      } else if (g.type === 'MultiPolygon') {
        g.coordinates = g.coordinates.map(function (poly) {
          return poly.map(function (r) { return simplifyRingFast(r, eps); });
        });
      }
    }
  }

  /**
   * 行政区划边界拉取：优先同源后端免 Referer 代理（彻底规避 DataV 403），
   * 仅当代理不可用时才降级无 Referer 直连 DataV。
   */
  function fetchDataVByAdcode(adcode) {
    const proxyUrl = BACKEND_GEO_PROXY_BASE + '/' + adcode;
    const fullUrl = DATAV_BASE_URL + '/' + adcode + '_full.json';
    const simpleUrl = DATAV_BASE_URL + '/' + adcode + '.json';
    const cacheKey = 'datav:' + adcode;

    if (jsonCache.has(cacheKey)) {
      return Promise.resolve(jsonCache.get(cacheKey));
    }
    if (inflightMap.has(cacheKey)) {
      return inflightMap.get(cacheKey);
    }

    const doProxyFetch = function () {
      return fetch(proxyUrl, { credentials: 'same-origin' }).then(function (resp) {
        if (!resp.ok) {
          throw new Error('Geo proxy HTTP ' + resp.status);
        }
        return resp.json().then(function (data) {
          if (!data || !Array.isArray(data.features)) {
            throw new Error('Invalid GeoJSON from proxy');
          }
          return data;
        });
      });
    };

    const doDirectFetch = function (url) {
      return fetch(url, { mode: 'cors', referrerPolicy: 'no-referrer' }).then(function (resp) {
        if (!resp.ok) {
          throw new Error('DataV HTTP ' + resp.status + ': ' + url);
        }
        return resp.json();
      });
    };

    const promise = doProxyFetch()
      .catch(function () {
        return doDirectFetch(fullUrl).catch(function () {
          return doDirectFetch(simpleUrl);
        });
      })
      .then(function (data) {
        simplifyDataVInPlace(data, adcode);
        registerAdcodes(data);
        jsonCache.set(cacheKey, data);
        inflightMap.delete(cacheKey);
        return data;
      })
      .catch(function (err) {
        inflightMap.delete(cacheKey);
        throw err;
      });

    inflightMap.set(cacheKey, promise);
    return promise;
  }

  /**
   * 加载全国 34 省 + 4 大战略海域一体化 GeoJSON
   */
  function loadChinaWithSea() {
    return fetchJsonCached(CHINA_WITH_SEA_URL, 'local:china_with_sea');
  }

  /**
   * 加载 4 大海域二级子海区 GeoJSON 及沿海港口坐标
   * @param {string} [seaName] 可选，如 '渤海海域' / '黄海海域' / '东海海域' / '南海海域'
   * @returns {Promise<{geoJson: object|null, ports: Array, allPorts: Array, seas: object}>}
   */
  function loadSeaZones(seaName) {
    return fetchJsonCached(SEA_ZONES_URL, 'local:sea_zones').then(function (data) {
      const seas = (data && data.seas) || {};
      const allPorts = Array.isArray(data && data.ports) ? data.ports : [];
      if (seaName) {
        const targetSea = isSubSeaRegion(seaName) ? SUB_SEA_TO_SEA[seaName] : seaName;
        const geoJson = seas[targetSea] || null;
        const ports = allPorts.filter(function (p) {
          return p && p.sea === targetSea;
        });
        return {
          seaName: targetSea,
          geoJson: geoJson,
          ports: ports,
          allPorts: allPorts,
          seas: seas
        };
      }
      return {
        seaName: null,
        geoJson: null,
        ports: allPorts,
        allPorts: allPorts,
        seas: seas
      };
    });
  }

  /**
   * 统一区域 GeoJSON 加载器（支持 NATION / SEA / PROVINCE / CITY 下钻）
   * 优先使用本地 static/geo/ 资产，未命中时自动降级请求阿里云 DataV GeoAtlas。
   * @param {string} regionName 区域名称（如 '黑龙江省'、'哈尔滨市'、'东海海域'）
   * @param {string} [level] 可选层级提示：'NATION' | 'SEA' | 'PROVINCE' | 'CITY'
   * @returns {Promise<object>} 标准 GeoJSON FeatureCollection
   */
  function loadRegionGeo(regionName, level) {
    const normalizedLevel = level ? String(level).toUpperCase() : '';
    const name = regionName ? String(regionName).trim() : '';

    if (!name || name === '全国' || name === '中国' || normalizedLevel === 'NATION' || normalizedLevel === 'NATIONAL') {
      return loadChinaWithSea();
    }

    // 海域下钻直接读取本地 sea_zones.json
    if (normalizedLevel === 'SEA' || isSeaRegion(name) || isSubSeaRegion(name)) {
      return loadSeaZones(name).then(function (res) {
        if (!res.geoJson) {
          throw new Error('Sea zone GeoJSON not found: ' + name);
        }
        return res.geoJson;
      });
    }

    // 优先命中本地省级离线包
    if (
      (normalizedLevel === 'PROVINCE' || !normalizedLevel) &&
      Object.prototype.hasOwnProperty.call(LOCAL_PROVINCE_FILES, name)
    ) {
      return fetchJsonCached(LOCAL_PROVINCE_FILES[name], 'local:province:' + name);
    }

    // 优先命中本地市级离线包
    if (
      (normalizedLevel === 'CITY' || !normalizedLevel) &&
      Object.prototype.hasOwnProperty.call(LOCAL_CITY_FILES, name)
    ) {
      return fetchJsonCached(LOCAL_CITY_FILES[name], 'local:city:' + name);
    }

    // 任意省/市自动降级到阿里云 DataV GeoAtlas
    const adcode = getAdcode(name);
    if (!adcode) {
      return Promise.reject(new Error('Unknown region adcode for DataV fallback: ' + name));
    }
    return fetchDataVByAdcode(adcode);
  }

  function clearCache() {
    jsonCache.clear();
    inflightMap.clear();
  }

  global.GrainShieldGeo = {
    SEA_NAMES: SEA_NAMES,
    SUB_SEA_TO_SEA: SUB_SEA_TO_SEA,
    PROVINCE_ADCODE: PROVINCE_ADCODE,
    CITY_ADCODE: CITY_ADCODE,
    LOCAL_PROVINCE_FILES: LOCAL_PROVINCE_FILES,
    LOCAL_CITY_FILES: LOCAL_CITY_FILES,
    isSeaRegion: isSeaRegion,
    isSubSeaRegion: isSubSeaRegion,
    getAdcode: getAdcode,
    registerAdcodes: registerAdcodes,
    loadChinaWithSea: loadChinaWithSea,
    loadSeaZones: loadSeaZones,
    loadRegionGeo: loadRegionGeo,
    clearCache: clearCache
  };
})(typeof window !== 'undefined' ? window : globalThis);
