schema = {
  "name": "mma_events",
  "version": "1.0",
  "fields": [
    {
      "name": "mw_id",
      "type": "int",
      "extra": "NOT NULL AUTO_INCREMENT",
      "doc": "MMA area identifier"
    },
    {
      "name": "event_tai",
      "extra": "NOT NULL",
      "type": "double",
      "doc": "Event time as MJD"
    },
    {
      "name": "event_date",
      "extra": "NOT NULL",
      "type": "date",
      "doc": "Event time as datetime"
    },
    {
      "name": "mocimage",
      "type": "longtext",
      "doc": "Image of MOC file"
    },
    {
      "name": "area10",
      "type": "double",
      "doc": "Area of 10% contour in sq deg"
    },
    {
      "name": "area50",
      "type": "double",
      "doc": "Area of 50% contour in sq deg"
    },
    {
      "name": "area90",
      "type": "double",
      "doc": "Area of 90% contour in sq deg"
    },
    {
      "name": "namespace",
      "extra": "NOT NULL",
      "type": "string",
      "doc": "Namespace: LVK, ICC, ICGB, etc"
    },
    {
      "name": "event_id",
      "extra": "NOT NULL",
      "type": "bigstring",
      "doc": "MMA event name"
    },
    {
      "name": "version",
      "type": "bigstring",
      "doc": "MMA event name"
    },
    {
      "name": "more_info",
      "type": "bigstring",
      "doc": "Description of event"
    },
    {
      "name": "params",
      "type": "JSON",
      "doc": "Parameters of the association"
    },
    {
      "name": "active",
      "type": "int",
      "doc": "Still interesting for counterparts"
    },
  ],
  "indexes": [
    "PRIMARY KEY (mw_id)"
  ]
}
