
	}

	private static Callback[] buildCallbacks(List<CallbackDefinition> callbackDefinitions,
			ManagedBeanRegistry beanRegistry) {
		if ( callbackDefinitions == null || callbackDefinitions.isEmpty() ) {
			return null;
		}
		else {
			final List<Callback> callbacks = new ArrayList<>();
			for ( CallbackDefinition definition : callbackDefinitions ) {
				callbacks.add( definition.createCallback( beanRegistry ) );
			}
			return callbacks.toArray( new Callback[0] );
		}
	}

}
