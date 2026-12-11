}
		else {
			// Either the latest supported version, or a newer/unknown one
			if ( major != 7 ) {
				log.unknownElasticsearchVersion( version );
			}
			return new Elasticsearch70ProtocolDialect();
		}
	}

}
