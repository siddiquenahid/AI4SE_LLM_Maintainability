		registryBuilder.registerCallbacks( entityClass,
				buildCallbacks( persistentClass.getCallbackDefinitions(), beanRegistry ) );

		for ( Property property : persistentClass.getDeclaredProperties() ) {
			registryBuilder.registerCallbacks( entityClass,
					buildCallbacks( persistentClass.getCallbackDefinitions(), beanRegistry ) );
		}