}
		else {
			/*
			 * Hibernate ORM doesn't have any metadata for this property,
			 * which means this property is transient.
			 * We don't need to worry about JPA's access type.
			 */
			if ( methodAccessXProperty != null ) {
				// We managed to find a declared, method-access XProperty on the current type. Use it.
				return PojoCommonsAnnotationsHelper.getUnderlyingMember( methodAccessXProperty );
			}
			else if ( fieldAccessXProperty != null ) {
				// We managed to find a declared, field-access XProperty on the current type. Use it.
				return PojoCommonsAnnotationsHelper.getUnderlyingMember( fieldAccessXProperty );
			}
			else {
				/*
				 * We did not manage to find a declared XProperty on the current type.
				 * Either the property is declared in a supertype, or it does not exist.
				 * Try to find the member used to access the same property in the closest supertype.
				 */
				return getPropertyMemberFromParentTypes( propertyName );
			}
		}
	}

	private Member getPropertyMemberFromParentTypes(String propertyName) {
		// TODO HSEARCH-3056 remove lambdas if possible
		return getAscendingSuperTypes()
				.skip( 1 ) // Ignore self
				.map( type -> type.getPropertyOrNull( propertyName ) )
				.filter( Objects::nonNull )
				.findFirst()
				.map( HibernateOrmClassPropertyModel::getMember )
				.orElse( null );
	}
}
