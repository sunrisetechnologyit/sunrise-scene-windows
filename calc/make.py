# test sheet (flat ODS) and LibreOffice profile: Italian interface, no first-run popups
import os
NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
      'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
      'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0"')

def sheet(path, a1="Anna Smith"):
    cell = lambda v, n=None: ('<table:table-cell table:style-name="c" office:value-type="float" office:value="%s"><text:p>%s</text:p></table:table-cell>' % (n, v)
                              if n is not None else '<table:table-cell table:style-name="c" office:value-type="string"><text:p>%s</text:p></table:table-cell>' % v)
    x = ('<?xml version="1.0" encoding="UTF-8"?><office:document %s office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.spreadsheet">'
         '<office:settings><config:config-item-set config:name="ooo:view-settings"><config:config-item-map-indexed config:name="Views"><config:config-item-map-entry>'
         '<config:config-item config:name="ViewId" config:type="string">view1</config:config-item><config:config-item config:name="ZoomType" config:type="short">0</config:config-item>'
         '<config:config-item config:name="ZoomValue" config:type="int">200</config:config-item></config:config-item-map-entry></config:config-item-map-indexed></config:config-item-set></office:settings>'
         '<office:automatic-styles><style:style style:name="co" style:family="table-column"><style:table-column-properties style:column-width="5cm"/></style:style>'
         '<style:style style:name="c" style:family="table-cell"><style:text-properties fo:font-size="22pt" fo:language="en" fo:country="US"/></style:style></office:automatic-styles>'
         '<office:body><office:spreadsheet><table:table table:name="Sheet1"><table:table-column table:style-name="co" table:number-columns-repeated="6"/>'
         '<table:table-row>%s%s</table:table-row></table:table></office:spreadsheet></office:body></office:document>') % (NS, cell(a1), cell("1250", 1250))
    open(path, "w", encoding="utf-8").write(x)

def profile(dirp):
    os.makedirs(os.path.join(dirp, "user"), exist_ok=True)
    item = lambda p, n, v: '<item oor:path="%s"><prop oor:name="%s" oor:op="fuse"><value>%s</value></prop></item>' % (p, n, v)
    x = ('<?xml version="1.0" encoding="UTF-8"?><oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
         + item("/org.openoffice.Office.Linguistic/General", "UILocale", "it")
         + item("/org.openoffice.Setup/L10N", "ooLocale", "it")
         + item("/org.openoffice.Office.Linguistic/General", "IsSpellAuto", "false")
         + item("/org.openoffice.Setup/L10N", "ooSetupSystemLocale", "it-IT")
         + item("/org.openoffice.Setup/Office", "ooSetupInstCompleted", "true")
         + item("/org.openoffice.Office.Common/Misc", "FirstRun", "false")
         + item("/org.openoffice.Office.Common/Misc", "ShowTipOfTheDay", "false")
         + item("/org.openoffice.Office.Common/Misc", "ShowDonation", "false")
         + '</oor:items>')
    open(os.path.join(dirp, "user", "registrymodifications.xcu"), "w", encoding="utf-8").write(x)
