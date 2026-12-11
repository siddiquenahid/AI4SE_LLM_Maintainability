			registryBuilder.registerCallbacks( persistentClass.getMappedClass(),
					buildCallbacks( persistentClass.getCallbackDefinitions(), beanRegistry ) );

			for ( Property property : persistentClass.getDeclaredProperties() ) {
				registryBuilder.registerCallbacks( persistentClass.getMappedClass(),
						buildCallbacks( persistentClass.getCallbackDefinitions(), beanRegistry ) );
			}