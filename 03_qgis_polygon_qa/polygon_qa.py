# -*- coding: utf-8 -*-
"""QGIS Processing script: Polygon QA report.

Checks a polygon layer and writes a copy with QA fields:
  qa_area_m2   area in square metres, computed in a projected CRS (a geographic layer is
               reprojected to the CRS you choose; areas are never computed in degrees)
  qa_valid     geometry validity (GEOS)
  qa_reason    validity error text, if any
  qa_dup       id of an earlier feature with an identical geometry, if any
  qa_sliver    thin "sliver" polygon (compactness below threshold) or smaller than minimum area
  qa_flag      short summary: OK / INVALID / DUPLICATE / SLIVER / SMALL

Install: Processing Toolbox > Scripts > Add Script to Toolbox... > polygon_qa.py
Runs on QGIS 3.28+ (tested on 3.44).
"""
import math

from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFeature, QgsFeatureSink,
                       QgsField, QgsFields, QgsGeometry, QgsProcessing, QgsProcessingAlgorithm,
                       QgsProcessingException, QgsProcessingParameterCrs, QgsProcessingParameterFeatureSink,
                       QgsProcessingParameterFeatureSource, QgsProcessingParameterNumber, QgsProject, QgsWkbTypes)
from qgis.PyQt.QtCore import QCoreApplication, QVariant


class PolygonQA(QgsProcessingAlgorithm):
    INPUT, AREA_CRS, MIN_AREA, MIN_COMPACT, OUTPUT = "INPUT", "AREA_CRS", "MIN_AREA", "MIN_COMPACT", "OUTPUT"

    def tr(self, s):
        return QCoreApplication.translate("PolygonQA", s)

    def createInstance(self):
        return PolygonQA()

    def name(self):
        return "polygon_qa"

    def displayName(self):
        return self.tr("Polygon QA report")

    def group(self):
        return self.tr("Data quality")

    def groupId(self):
        return "data_quality"

    def shortHelpString(self):
        return self.tr("Flags invalid, duplicate, sliver and very small polygons and adds a metric area field. "
                       "Areas are computed in a projected CRS; a geographic input is reprojected to 'Area CRS'.")

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource(self.INPUT, self.tr("Polygon layer"),
                                                              [QgsProcessing.TypeVectorPolygon]))
        self.addParameter(QgsProcessingParameterCrs(self.AREA_CRS, self.tr("Area CRS (used if input is geographic)"),
                                                    "EPSG:3857", optional=True))
        self.addParameter(QgsProcessingParameterNumber(self.MIN_AREA, self.tr("Minimum area (m²)"),
                                                       QgsProcessingParameterNumber.Double, 1.0, minValue=0))
        self.addParameter(QgsProcessingParameterNumber(self.MIN_COMPACT, self.tr("Minimum compactness (0-1)"),
                                                       QgsProcessingParameterNumber.Double, 0.05, minValue=0,
                                                       maxValue=1))
        self.addParameter(QgsProcessingParameterFeatureSink(self.OUTPUT, self.tr("QA result")))

    def processAlgorithm(self, parameters, context, feedback):
        src = self.parameterAsSource(parameters, self.INPUT, context)
        if src is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, self.INPUT))
        min_area = self.parameterAsDouble(parameters, self.MIN_AREA, context)
        min_comp = self.parameterAsDouble(parameters, self.MIN_COMPACT, context)
        crs = src.sourceCrs()
        xform = None
        if crs.isGeographic():
            area_crs = self.parameterAsCrs(parameters, self.AREA_CRS, context)
            if not area_crs.isValid() or area_crs.isGeographic():
                raise QgsProcessingException(self.tr("Input is geographic: choose a projected Area CRS "
                                                     "(e.g. the local UTM or national grid)."))
            xform = QgsCoordinateTransform(crs, area_crs, QgsProject.instance())
            feedback.pushWarning(self.tr("Input CRS {} is geographic; areas computed in {}.")
                                 .format(crs.authid(), area_crs.authid()))
            if area_crs.authid() == "EPSG:3857":
                feedback.pushWarning(self.tr("EPSG:3857 distorts area strongly away from the equator; "
                                             "prefer a local projected CRS."))

        fields = QgsFields(src.fields())
        for n, t in (("qa_area_m2", QVariant.Double), ("qa_valid", QVariant.Bool), ("qa_reason", QVariant.String),
                     ("qa_dup", QVariant.LongLong), ("qa_sliver", QVariant.Bool), ("qa_flag", QVariant.String)):
            fields.append(QgsField(n, t))
        sink, dest = self.parameterAsSink(parameters, self.OUTPUT, context, fields, src.wkbType(), crs)

        seen = {}
        counts = {"OK": 0, "INVALID": 0, "DUPLICATE": 0, "SLIVER": 0, "SMALL": 0, "EMPTY": 0}
        total = src.featureCount() or 1
        for i, f in enumerate(src.getFeatures()):
            if feedback.isCanceled():
                break
            g = QgsGeometry(f.geometry())
            out = QgsFeature(fields)
            out.setGeometry(f.geometry())
            attrs = f.attributes()
            if g.isNull() or g.isEmpty():
                out.setAttributes(attrs + [None, False, "empty geometry", None, False, "EMPTY"])
                counts["EMPTY"] += 1
                sink.addFeature(out, QgsFeatureSink.FastInsert)
                continue
            errors = g.validateGeometry(QgsGeometry.ValidatorGeos)
            valid = not errors
            reason = "; ".join(e.what() for e in errors)[:250]
            m = QgsGeometry(g)
            if xform:
                m.transform(xform)
            area = m.area()
            perim = m.length()
            compact = (4 * math.pi * area / perim ** 2) if perim > 0 else 0.0   # 1 = circle
            key = g.asWkb().data() if hasattr(g.asWkb(), "data") else bytes(g.asWkb())
            dup = seen.get(key)
            if dup is None:
                seen[key] = f.id()
            sliver = compact < min_comp
            small = area < min_area
            flag = ("INVALID" if not valid else "DUPLICATE" if dup is not None else
                    "SLIVER" if sliver else "SMALL" if small else "OK")
            counts[flag] += 1
            out.setAttributes(attrs + [round(area, 2), valid, reason or None, dup, sliver, flag])
            sink.addFeature(out, QgsFeatureSink.FastInsert)
            feedback.setProgress(int(100 * i / total))

        feedback.pushInfo(self.tr("QA summary: ") + ", ".join("{} {}".format(k, v) for k, v in counts.items() if v))
        return {self.OUTPUT: dest, "COUNTS": counts}
