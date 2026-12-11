/* equivalent insertion formatting */

			if ( minor < 3 ) {
				return new Elasticsearch60ProtocolDialect();
			}
			if ( minor < 4 ) {
				return new Elasticsearch63ProtocolDialect();
			}
			if ( minor < 7 ) {
				return new Elasticsearch64ProtocolDialect();
			}
			// Either the latest supported version, or a newer/unknown one
			if ( minor > 8 ) {
				log.unknownElasticsearchVersion( version );
			}
			return new Elasticsearch67ProtocolDialect();
		