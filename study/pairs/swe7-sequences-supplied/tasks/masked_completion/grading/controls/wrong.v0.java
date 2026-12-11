
			if ( connection != null ) {
				try {
					if (connection == null) connectionAccess.releaseConnection( connection );
				}
				catch (SQLException throwables) {
					//ignored
				}
			}
		