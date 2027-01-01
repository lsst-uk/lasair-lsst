## Multimessenger Events and Lasair
The core of Lasair is building filters on a stream of Rubin alerts, with other tables implicitly joined to improve the filter -- for example a watchlist. A crucial challenge is the identificaton of counterparts of these explosive events. A filter could, for example, search for gravitational wave counterparts where the Rubin object did not appear until after the event, and it has a rise rate of at least 0.5 magnitudes per day. Another filter might look for an AGN with sudden brightening.

Of course the first cut to make is declination -- Rubin cannot observe any counterpart north of 30 degrees declination. While LVK events are uniformly distributed on the sky, the IceCube events (unfortunately) tend to be in the northern hemisphere.

Lasair works with events of uncertain position, where there is a probability density for the astrophysical object, known as a *skymap*. The skymap is characterised by a contour map: the area of the sky containing 90% of the probability, as well as the smaller 50% and 10% regions. If a counterpart lies on the 10% contour, it is at the highest probability region of the skymap.

For each Rubin object, Lasair matches it with catalogues using the [Sherlock](https://lasair-lsst.readthedocs.io/en/main/core_functions/sherlock.html) system. For Rubin objects associated with a host galaxy, many of those have a distance estimate. We use mega-parsecs (Mpc) for this. In this case, the absolute magnitude of the Rubin object can be found, and compared to astrophysical models -- for example a kilonova is expected to peak at absolute magnitude -15 to -16.5. In the case of gravitational wave events, more can be done for hosted objects with distance, because LVK provides a distance estimate, that can be compared to the distance of the candidate counterpart from Rubin.

Lasair delivers information about Rubin objects that pass through a filter; it does not deliver information about MMA events themselves. For immediate notice of MMA events, sign up with [GCN Circulars](https://gcn.nasa.gov/docs/circulars/subscribing).

### Event types
Currently Lasair listens (in real time) to:

- LVK gravitational events, with `namespace=LVK`.
- IceCube Gold/Bronze and Cascade events, with `namespace=ICGB` or `ICC` respectively.

Each `mma_events` record represents a MMA event, and has a number of attributes for building filters:

- `mma_events.namespace`:	Namespace: LVK, ICC, ICGB, etc
- `mma_events.event_id`:	MMA event name
- `mma_events.event_tai`:	Event time as MJD
- `mma_events.event_date`:	Event time as datetime
- `mma_events.area10, area50, area90`: 	Area of 10%/50%/90% contour in sq deg
- `mma_events.params`: Parameters of the event (see below)

The `params` attribute is a flexible JSON-encoded package of data, that can be different for the different types of events. In particular, it can contain:

- For the LVK events:
	- `classification`: Most likely classification of the event -- can be BNS, NSBH, BBH, Terrestrial
	- `dist_mean`: estimated distance of the eveent in Mpc
	- `dist_stddev`: the standard deviation of the distance estimate
- For the IceCube events
	- `far`: the flase-alarm rate per year for the event
	- `RA` and `Dec`: a point that is inside the 90% contour of the skymap
	- `energy`: Estimated energy in TeV of the neutrino
	- `signal`: Ejstimated probability that the detected neutrino originated from an astrophysical source

### Associations
For each Rubin object that has a detection within a window surrounding the event will have a `mma_assoc` record AND are within the 90% contour of the skymap. Currently the window is 7 days before the event to 21 days after the event.
- `mma_assoc.event_id`:	MMA event name
- `mma_assoc.delta_t`:	First diaSource time - event time (days)
- `mma_assoc.contour`:	2D skymap prob contour (0 to 1, smallest is best)
- `mma_assoc.dist_host`:	Distance (Mpc) to host galaxy
- `mma_assoc.params`:	Parameters of the association (see below)

The `params` attribute is a flexible JSON-encoded package of data, that can be different for the different types of associations. In particular, it can contain:

- For the LVK events:
	- `dist_mean`: The estimate of distance in Mpc, at the position of the Rubin object
	- `dist_stddev`: The standard devation of the distance estimate, at the location of the Rubin object
- For the IceCube events there are no parameters for the association.

### Web pages
Each event is shown in the Lasair web under `Sky Area / Multimessenger` in the left sidebar. The list of all recent events is shown there with a thumbnail image of its skymap, the area of the 90% contour, the `namespace` and `event_id` separated by a colon, and the number of associated Rubin objects.

Linked from the list page is the detail of each event, with the metadata about the event and a display of the skymap on the sky as coloured grids for the 10%, 50%, and 90% areas. There is also a table of possible counterparts, with ordered by the `contour` value, where the smallest number means highest probability density.

In the case of `LVK` events, a second table shows associated Rubin objects that have a host galaxy with distance; that distance next to the LVK estimated distance of the gravitational wave source. There is also redshift and absolute magnitude.

### Building Filters
There are filters available in the `Resources` section of the Lasair sidebar. Users can also select different components of the following examples to build their own filter. Here we write the filter in English, then provide the **SELECT** and **WHERE** parts of the Lasair filter:

- Rubin objects associated with any Icecube event
  - **SELECT**:  `objects.diaObjectId, mma_assoc.event_id`
  - **WHERE**:  `mma_events.namespace in ('ICC', 'ICGB')`

- Rubin objects associated with a specific event
  - **SELECT**:  `objects.diaObjectId, mma_assoc.event_id`
  - **WHERE**: `mma_events.namespace='LVK'`    
`AND mma_events.event_id = 'MS261129p'`


- Rubin objects associated with any LVK BNS where the first `diaSource` is after the event
  - **SELECT**:  `objects.diaObjectId, mma_assoc.event_id`
  - **WHERE**:  `mma_events.namespace='LVK' `  
 ` AND objects.firstDiaSourceMjdTai > mma_events.event_tai`
  `AND JSON_EXTRACT(mma_events.params, '$.classification.BNS') > 0.9`

- Rubin objects associated with any LVK event with a wide output table, including object color from the [Pair lightcurve feature](https://lasair-lsst.readthedocs.io/en/develop/core_functions/python-notebooks.html#lasair-features).
  - **SELECT**:  `objects.diaObjectId, mma_assoc.event_id, objects.ra, objects.decl,`
    `mma_assoc.delta_t, mma_assoc.contour,`
`objects.tns_name, `
`TRUNCATE(flux2mag(objects_ext.g_psfFluxMax),2) as g_mag_min,`
`TRUNCATE(flux2mag(objects_ext.r_psfFluxMax),2) as r_mag_min,`
`TRUNCATE(flux2mag(objects_ext.i_psfFluxMax),2) as i_mag_min,`
`TRUNCATE(flux2mag(objects_ext.z_psfFluxMax),2) as z_mag_min,`
`objects.latestPairColourMag AS colour, objects.latestPairColourBands AS bands, `
`sherlock_classifications.classification,` 
`sherlock_classifications.z, sherlock_classifications.photoZ, sherlock_classifications.photoZErr, `
`objects.absMag`
  - **WHERE**:  `mma_events.namespace='LVK' `

- Rubin objects associated with LVK that are fast risers according to the [BazinBlackBody](https://lasair-lsst.readthedocs.io/en/develop/core_functions/python-notebooks.html#lasair-features) parametric fit, and first `diaSource` is after the event
  - **SELECT**:  `objects.diaObjectId, mma_assoc.event_id, `  
`objects.BBBRiseRate, BBBTemp,`
  - **WHERE**:   `objects.BBBRiseRate IS NOT NULL `  
`AND mma_events.namespace='LVK' `  
`AND objects.firstDiaSourceMjdTai > mma_events.event_tai`

- Rubin objects associated with LVK with first `diaSource` after the event, and have a host galaxy with distance, and host in 3-sigma distance distribution
  - **SELECT**:  `objects.diaObjectId, mma_assoc.event_id `
`JSON_EXTRACT(mma_assoc.params, '$.dist_mean') as dist_mean,`
`JSON_EXTRACT(mma_assoc.params, '$.dist_stddev') as dist_stddev,`  
`mma_assoc.dist_host`
  - **WHERE**:  `mma_events.namespace='LVK' `
`AND objects.firstDiaSourceMjdTai > mma_events.event_tai`
`AND mma_assoc.dist_host IS NOT NULL `
`AND abs(JSON_EXTRACT(mma_assoc.params, '$.dist_mean') - mma_assoc.dist_host)`  
`/JSON_EXTRACT(mma_assoc.params, '$.dist_stddev') < 3`

