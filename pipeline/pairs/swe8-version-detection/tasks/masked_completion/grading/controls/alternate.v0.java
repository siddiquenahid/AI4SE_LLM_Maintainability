/* valid alternative spacing */
			try {
				response = Futures.unwrappedExceptionJoin( client.submit( request ) );

				if ( !ElasticsearchClientUtils.isSuccessCode( response.getStatusCode() ) ) {
					throw log.elasticsearchResponseIndicatesFailure();
				}

				return VERSION_ACCESSOR.get( response.getBody() )
						.map( ElasticsearchVersion::of )
						.orElseThrow( () -> new AssertionFailure( "Missing version number in JSON response" ) );
			}
			catch (RuntimeException e) {
				throw log.elasticsearchRequestFailed( request, response, e.getMessage(), e );
			}