Ext.ns("xlmeng.ncompare");

xlmeng.ncompare = Ext.extend(SYNO.SDS.AppInstance, {
  appWindowName: "xlmeng.ncompare.MainWindow",

  constructor: function(config) {
    xlmeng.ncompare.superclass.constructor.call(this, config);
  }
});

xlmeng.ncompare.MainWindow = Ext.extend(SYNO.SDS.AppWindow, {
  constructor: function(config) {
    config = config || {};
    xlmeng.ncompare.MainWindow.superclass.constructor.call(this, Ext.apply({
      title: "NCompare",
      width: 1200,
      height: 800,
      minWidth: 900,
      minHeight: 600,
      maximizable: true,
      minimizable: true,
      resizable: true,
      layout: "fit",
      items: [{
        xtype: "box",
        autoEl: {
          tag: "iframe",
          src: "/webman/3rdparty/ncompare/index.html",
          frameborder: "0",
          style: "width:100%;height:100%;border:0;background:#0b1015;"
        }
      }]
    }, config));
  }
});
